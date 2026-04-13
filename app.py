import os
import pandas as pd
from datetime import datetime
from io import BytesIO
from flask import Flask, render_template, request, redirect, url_for, session, flash, abort, send_file
from flask_sqlalchemy import SQLAlchemy
from werkzeug.security import generate_password_hash, check_password_hash
from werkzeug.utils import secure_filename

app = Flask(__name__)
app.secret_key = 'innovation_platform_v1_stable'

# 路径配置
BASE_DIR = os.path.abspath(os.path.dirname(__file__))
app.config['SQLALCHEMY_DATABASE_URI'] = 'sqlite:///' + os.path.join(BASE_DIR, 'factory.db')
app.config['UPLOAD_FOLDER'] = os.path.join(BASE_DIR, 'static/uploads')
app.config['MAX_CONTENT_LENGTH'] = 20 * 1024 * 1024 

if not os.path.exists(app.config['UPLOAD_FOLDER']):
    os.makedirs(app.config['UPLOAD_FOLDER'])

db = SQLAlchemy(app)

# --- 数据库模型 ---
class User(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    username = db.Column(db.String(50), unique=True, nullable=False)
    password = db.Column(db.String(200), nullable=False)
    real_name = db.Column(db.String(50))
    dept = db.Column(db.String(50))
    role = db.Column(db.String(20))
    status = db.Column(db.Integer, default=1)

class MonthlyNode(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    year_month = db.Column(db.String(20), unique=True, nullable=False)
    title = db.Column(db.String(100), nullable=False)
    content = db.Column(db.Text)
    is_visible = db.Column(db.Integer, default=1)
    created_at = db.Column(db.DateTime, default=datetime.now)
    updated_at = db.Column(db.DateTime, default=datetime.now, onupdate=datetime.now)

class Suggestion(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey('user.id'))
    title = db.Column(db.String(100), nullable=False)
    category = db.Column(db.String(50))
    desc_now = db.Column(db.Text)      
    desc_plan = db.Column(db.Text)     
    desc_result = db.Column(db.Text)   
    file_path = db.Column(db.String(200))
    status = db.Column(db.String(20), default='待审核') 
    implement_status = db.Column(db.String(100), default='未开始')
    reply = db.Column(db.Text)         
    created_at = db.Column(db.DateTime, default=datetime.now)
    user = db.relationship('User', backref='suggestions')

# --- 自动初始化 ---
with app.app_context():
    db.create_all()
    admin = User.query.filter_by(username='admin').first()
    if not admin:
        admin = User(username='admin', password=generate_password_hash('admin123'), 
                     real_name='系统管理员', role='admin', dept='')
        db.session.add(admin)
    db.session.commit()

# --- 路由逻辑 ---
@app.route('/')
def index(): 
    return redirect(url_for('login'))

@app.route('/login', methods=['GET', 'POST'])
def login():
    if request.method == 'POST':
        u, p = request.form.get('u', '').strip(), request.form.get('p', '').strip()
        user = User.query.filter_by(username=u).first()
        if user and check_password_hash(user.password, p):
            if user.status == 0: 
                flash("账号已被禁用", "danger")
                return redirect(url_for('login'))
            session.update({'user_id': user.id, 'role': user.role, 'name': user.real_name, 'dept': user.dept})
            return redirect(url_for('admin_dash' if user.role in ['admin', 'leader'] else 'staff_dash'))
        flash("账号或密码错误", "danger")
    return render_template('login.html')

@app.route('/admin_dash')
def admin_dash():
    if session.get('role') not in ['admin', 'leader']: 
        return redirect(url_for('login'))
    
    # 获取当前年月
    current_year_month = datetime.now().strftime('%Y-%m')
    
    stats = {
        'total': Suggestion.query.count(),
        'pending': Suggestion.query.filter_by(status='待审核').count(),
        'accepted': Suggestion.query.filter_by(status='已采纳').count(),
    }
    sugs = Suggestion.query.order_by(Suggestion.created_at.desc()).all()
    all_staff = User.query.filter_by(role='staff', status=1).all()
    sub_uids = [s.user_id for s in Suggestion.query.with_entities(Suggestion.user_id).distinct()]
    unsubmitted = [u for u in all_staff if u.id not in sub_uids]
    
    # 获取本月未提交员工
    current_month_start = datetime(datetime.now().year, datetime.now().month, 1)
    current_month_sugs = Suggestion.query.filter(
        Suggestion.created_at >= current_month_start
    ).with_entities(Suggestion.user_id).distinct()
    current_month_submitted_ids = [s[0] for s in current_month_sugs]
    unsubmitted_this_month = [u for u in all_staff if u.id not in current_month_submitted_ids]
    
    all_users = User.query.filter(User.role.in_(['staff', 'leader'])).all()
    accepted_sugs = Suggestion.query.filter_by(status='已采纳').order_by(Suggestion.created_at.desc()).all()
    
    implement_stats = {
        'total': len(accepted_sugs),
        'not_started': len([s for s in accepted_sugs if s.implement_status == '未开始']),
        'in_progress': len([s for s in accepted_sugs if s.implement_status == '进行中']),
        'completed': len([s for s in accepted_sugs if s.implement_status == '已完成']),
    }
    
    # 获取所有月度节点
    monthly_nodes = MonthlyNode.query.order_by(MonthlyNode.year_month.desc()).all()
    
    # 获取或创建当前月份的节点
    current_node = MonthlyNode.query.filter_by(year_month=current_year_month).first()
    
    return render_template('admin_dash.html', 
                          sugs=sugs, 
                          stats=stats, 
                          unsubmitted=unsubmitted,
                          unsubmitted_this_month=unsubmitted_this_month,
                          all_users=all_users, 
                          accepted_sugs=accepted_sugs, 
                          implement_stats=implement_stats,
                          monthly_nodes=monthly_nodes,
                          current_node=current_node,
                          current_year_month=current_year_month)

@app.route('/update_sug/<int:id>', methods=['POST'])
def update_sug(id):
    if session.get('role') not in ['admin', 'leader']: 
        abort(403)
    
    sug = Suggestion.query.get_or_404(id)
    sug.status = request.form.get('status')
    sug.implement_status = request.form.get('implement_status')
    sug.reply = request.form.get('reply')
    db.session.commit()
    flash("审批成功", "success")
    return redirect(url_for('admin_dash'))

@app.route('/export_excel')
def export_excel():
    if session.get('role') not in ['admin', 'leader']: 
        abort(403)
    try:
        sugs = Suggestion.query.all()
        data = [{
            '提交时间': s.created_at.strftime('%Y-%m-%d'),
            '部门': s.user.dept, '姓名': s.user.real_name, '标题': s.title,
            '现状内容': s.desc_now, '改进方案': s.desc_plan, '预期效果': s.desc_result,
            '当前状态': s.status, '落实进度': s.implement_status, '批复意见': s.reply
        } for s in sugs]
        df = pd.DataFrame(data)
        output = BytesIO()
        with pd.ExcelWriter(output, engine='openpyxl') as writer:
            df.to_excel(writer, index=False)
        output.seek(0)
        return send_file(output, as_attachment=True, download_name=f"建议汇总_{datetime.now().strftime('%m%d')}.xlsx")
    except Exception as e:
        flash(f"导出失败: {str(e)}", "danger")
        return redirect(url_for('admin_dash'))

# --- 修改密码 ---
@app.route('/change_password', methods=['POST'])
def change_password():
    if 'user_id' not in session:
        return redirect(url_for('login'))
    
    old_password = request.form.get('old_password', '').strip()
    new_password = request.form.get('new_password', '').strip()
    confirm_password = request.form.get('confirm_password', '').strip()
    
    # 验证
    if not all([old_password, new_password, confirm_password]):
        flash("请填写所有字段", "danger")
        return redirect(request.referrer or (url_for('staff_dash') if session.get('role') == 'staff' else url_for('admin_dash')))
    
    # 检查新密码格式
    if len(new_password) < 6:
        flash("新密码至少需要 6 个字符", "danger")
        return redirect(request.referrer or (url_for('staff_dash') if session.get('role') == 'staff' else url_for('admin_dash')))
    
    # 检查两次密码一致
    if new_password != confirm_password:
        flash("两次输入的新密码不一致", "danger")
        return redirect(request.referrer or (url_for('staff_dash') if session.get('role') == 'staff' else url_for('admin_dash')))
    
    # 获取当前用户
    user = User.query.get(session.get('user_id'))
    
    # 验证旧密码
    if not check_password_hash(user.password, old_password):
        flash("旧密码错误", "danger")
        return redirect(request.referrer or (url_for('staff_dash') if session.get('role') == 'staff' else url_for('admin_dash')))
    
    # 检查新密码和旧密码是否相同
    if old_password == new_password:
        flash("新密码不能与旧密码相同", "danger")
        return redirect(request.referrer or (url_for('staff_dash') if session.get('role') == 'staff' else url_for('admin_dash')))
    
    # 更新密码
    user.password = generate_password_hash(new_password)
    db.session.commit()
    
    flash("密码修改成功，请重新登录", "success")
    session.clear()
    return redirect(url_for('login'))

# --- 用户管理 ---
@app.route('/add_user', methods=['POST'])
def add_user():
    if session.get('role') != 'admin': 
        abort(403)
    
    username = request.form.get('username', '').strip()
    password = request.form.get('password', '').strip()
    real_name = request.form.get('real_name', '').strip()
    dept = request.form.get('dept', '').strip()
    role = request.form.get('role', 'staff')
    
    if not all([username, password, real_name, dept]):
        flash("请填写所有字段", "danger")
        return redirect(url_for('admin_dash'))
    
    if len(username) < 3:
        flash("用户名至少 3 个字符", "danger")
        return redirect(url_for('admin_dash'))
    
    if len(password) < 6:
        flash("密码至少 6 个字符", "danger")
        return redirect(url_for('admin_dash'))
    
    if User.query.filter_by(username=username).first():
        flash("用户名已存在", "danger")
        return redirect(url_for('admin_dash'))
    
    new_user = User(
        username=username,
        password=generate_password_hash(password),
        real_name=real_name,
        dept=dept,
        role=role,
        status=1
    )
    db.session.add(new_user)
    db.session.commit()
    flash(f"用户 {real_name} 已添加成功", "success")
    return redirect(url_for('admin_dash'))

@app.route('/batch_add_users', methods=['POST'])
def batch_add_users():
    if session.get('role') != 'admin': 
        abort(403)
    
    # 获取表单数据
    names = request.form.getlist('name[]')
    work_ids = request.form.getlist('work_id[]')
    depts = request.form.getlist('dept[]')
    passwords = request.form.getlist('password[]')
    
    success_count = 0
    error_messages = []
    
    # 验证数据
    if not names or len(names) == 0:
        flash("请至少添加一个员工", "danger")
        return redirect(url_for('admin_dash'))
    
    # 遍历每一行
    for i, name in enumerate(names):
        try:
            name = name.strip()
            work_id = work_ids[i].strip() if i < len(work_ids) else ""
            dept = depts[i].strip() if i < len(depts) else ""
            password = passwords[i].strip() if i < len(passwords) else ""
            
            # 跳过空行
            if not name or not work_id or not dept or not password:
                error_messages.append(f"第 {i+1} 行：所有字段都必须填写")
                continue
            
            # 验证密码长度
            if len(password) < 6:
                error_messages.append(f"第 {i+1} 行（{name}）：密码至少 6 个字符")
                continue
            
            # 检查工号是否已存在
            existing = User.query.filter_by(username=work_id).first()
            if existing:
                error_messages.append(f"第 {i+1} 行（{name}）：工号 {work_id} 已存在")
                continue
            
            # 创建新用户
            new_user = User(
                username=work_id,
                password=generate_password_hash(password),
                real_name=name,
                dept=dept,
                role='staff',
                status=1
            )
            db.session.add(new_user)
            success_count += 1
            
        except Exception as e:
            error_messages.append(f"第 {i+1} 行：{str(e)}")
    
    # 提交所有更改
    try:
        db.session.commit()
        flash(f"成功添加 {success_count} 个员工", "success")
    except Exception as e:
        db.session.rollback()
        flash(f"保存失败：{str(e)}", "danger")
        return redirect(url_for('admin_dash'))
    
    # 显示错误信息
    if error_messages:
        error_text = "\n".join(error_messages)
        flash(f"完成，但有 {len(error_messages)} 行出错。详情：{error_text}", "warning")
    
    return redirect(url_for('admin_dash'))

@app.route('/delete_user/<int:user_id>', methods=['POST'])
def delete_user(user_id):
    if session.get('role') != 'admin': 
        abort(403)
    
    user = User.query.get_or_404(user_id)
    
    if user.role == 'admin':
        flash("无法删除管理员账号", "danger")
        return redirect(url_for('admin_dash'))
    
    if user.id == session.get('user_id'):
        flash("无法删除自己", "danger")
        return redirect(url_for('admin_dash'))
    
    username = user.username
    db.session.delete(user)
    db.session.commit()
    flash(f"用户 {username} 已删除", "success")
    return redirect(url_for('admin_dash'))

@app.route('/disable_user/<int:user_id>', methods=['POST'])
def disable_user(user_id):
    if session.get('role') != 'admin': 
        abort(403)
    
    user = User.query.get_or_404(user_id)
    
    if user.role == 'admin':
        flash("无法禁用管理员账号", "danger")
        return redirect(url_for('admin_dash'))
    
    user.status = 0 if user.status == 1 else 1
    db.session.commit()
    status_text = "已启用" if user.status == 1 else "已禁用"
    flash(f"用户 {user.real_name} {status_text}", "success")
    return redirect(url_for('admin_dash'))

@app.route('/edit_user/<int:user_id>', methods=['POST'])
def edit_user(user_id):
    if session.get('role') != 'admin': 
        abort(403)
    
    user = User.query.get_or_404(user_id)
    
    real_name = request.form.get('real_name', '').strip()
    dept = request.form.get('dept', '').strip()
    new_password = request.form.get('new_password', '').strip()
    
    if real_name:
        user.real_name = real_name
    if dept:
        user.dept = dept
    if new_password:
        if len(new_password) < 6:
            flash("新密码至少 6 个字符", "danger")
            return redirect(url_for('admin_dash'))
        user.password = generate_password_hash(new_password)
    
    db.session.commit()
    flash(f"用户 {user.real_name} 已更新", "success")
    return redirect(url_for('admin_dash'))

# --- 月度节点管理 ---
@app.route('/add_monthly_node', methods=['POST'])
def add_monthly_node():
    if session.get('role') != 'admin': 
        abort(403)
    
    year_month = request.form.get('year_month', '').strip()
    title = request.form.get('title', '').strip()
    content = request.form.get('content', '').strip()
    
    if not all([year_month, title]):
        flash("年月和标题不能为空", "danger")
        return redirect(url_for('admin_dash'))
    
    #    查是否已存在
    existing = MonthlyNode.query.filter_by(year_month=year_month).first()
    if existing:
        flash("该月份的节点已存在", "danger")
        return redirect(url_for('admin_dash'))
    
    new_node = MonthlyNode(
        year_month=year_month,
        title=title,
        content=content,
        is_visible=1
    )
    db.session.add(new_node)
    db.session.commit()
    flash(f"月度节点 {year_month} 已添加", "success")
    return redirect(url_for('admin_dash'))

@app.route('/update_monthly_node/<int:node_id>', methods=['POST'])
def update_monthly_node(node_id):
    if session.get('role') != 'admin': 
        abort(403)
    
    node = MonthlyNode.query.get_or_404(node_id)
    
    title = request.form.get('title', '').strip()
    content = request.form.get('content', '').strip()
    is_visible = request.form.get('is_visible', '1')
    
    if title:
        node.title = title
    if content:
        node.content = content
    node.is_visible = int(is_visible)
    node.updated_at = datetime.now()
    
    db.session.commit()
    flash(f"月度节点 {node.year_month} 已更新", "success")
    return redirect(url_for('admin_dash'))

@app.route('/delete_monthly_node/<int:node_id>', methods=['POST'])
def delete_monthly_node(node_id):
    if session.get('role') != 'admin': 
        abort(403)
    
    node = MonthlyNode.query.get_or_404(node_id)
    year_month = node.year_month
    db.session.delete(node)
    db.session.commit()
    flash(f"月度节点 {year_month} 已删除", "success")
    return redirect(url_for('admin_dash'))

@app.route('/toggle_node_visibility/<int:node_id>', methods=['POST'])
def toggle_node_visibility(node_id):
    if session.get('role') != 'admin': 
        abort(403)
    
    node = MonthlyNode.query.get_or_404(node_id)
    node.is_visible = 0 if node.is_visible == 1 else 1
    node.updated_at = datetime.now()
    db.session.commit()
    
    status = "显示" if node.is_visible == 1 else "隐藏"
    flash(f"月度节点 {node.year_month} 已{status}", "success")
    return redirect(url_for('admin_dash'))

@app.route('/staff_dash', methods=['GET', 'POST'])
def staff_dash():
    if 'user_id' not in session: 
        return redirect(url_for('login'))
    if request.method == 'POST':
        f = request.files.get('file')
        fname = None
        if f and f.filename:
            fname = datetime.now().strftime('%Y%m%d%H%M%S') + "_" + secure_filename(f.filename)
            f.save(os.path.join(app.config['UPLOAD_FOLDER'], fname))
        ns = Suggestion(user_id=session['user_id'], title=request.form['title'], category=request.form['category'],
                        desc_now=request.form['desc_now'], desc_plan=request.form['desc_plan'], 
                        desc_result=request.form['desc_result'], file_path=fname)
        db.session.add(ns)
        db.session.commit()
        flash("建议已提交", "success")
        return redirect(url_for('staff_dash'))
    my_sugs = Suggestion.query.filter_by(user_id=session['user_id']).order_by(Suggestion.created_at.desc()).all()
    return render_template('staff_dash.html', sugs=my_sugs)

@app.route('/logout')
def logout(): 
    session.clear()
    return redirect(url_for('login'))

if __name__ == '__main__': 
    app.run(host='0.0.0.0', port=5000)