/* ==========================================
   创新建议平台 - JavaScript
   ========================================== */

// 初始化
document.addEventListener('DOMContentLoaded', () => {
    initializeFeatherIcons();
});

// 初始化 Feather Icons
function initializeFeatherIcons() {
    if (typeof feather !== 'undefined') {
        feather.replace();
    }
}

// 工具函数
const Utils = {
    // 显示通知
    showNotification(message, type = 'info') {
        const alert = document.createElement('div');
        alert.className = `alert alert-${type}`;
        alert.textContent = message;
        
        const container = document.querySelector('.page-container');
        if (container) {
            container.insertBefore(alert, container.firstChild);
            
            // 5秒后自动移除
            setTimeout(() => alert.remove(), 5000);
        }
    },

    // 确认对话框
    confirm(message) {
        return window.confirm(message);
    },

    // 获取URL参数
    getQueryParam(param) {
        const params = new URLSearchParams(window.location.search);
        return params.get(param);
    }
};

// 标签页切换
document.addEventListener('DOMContentLoaded', () => {
    document.querySelectorAll('.tab-button').forEach(button => {
        button.addEventListener('click', () => {
            const tabName = button.dataset.tab;
            
            // 隐藏所有标签页
            document.querySelectorAll('.tab-content').forEach(content => {
                content.classList.remove('active');
            });
            
            // 移除所有按钮的 active 类
            document.querySelectorAll('.tab-button').forEach(btn => {
                btn.classList.remove('active');
            });
            
            // 显示选中的标签页和按钮
            const activeTab = document.getElementById(tabName);
            if (activeTab) {
                activeTab.classList.add('active');
            }
            button.classList.add('active');
        });
    });

    // 批量添加员工功能
    const batchAddForm = document.getElementById('batchAddForm');
    if (batchAddForm) {
        batchAddForm.addEventListener('submit', function(e) {
            const tbody = document.getElementById('batchTableBody');
            const rows = tbody.querySelectorAll('.batch-row');
            
            let hasData = false;
            for (let row of rows) {
                const inputs = row.querySelectorAll('input');
                const hasAllFields = Array.from(inputs).every(input => input.value.trim() !== '');
                if (hasAllFields) {
                    hasData = true;
                }
            }

            if (!hasData) {
                e.preventDefault();
                alert('请至少填写一行完整的员工信息');
            }
        });
    }
});

// 批量添加员工 - 动态行管理
function addRow() {
    const tbody = document.getElementById('batchTableBody');
    const newRow = document.createElement('tr');
    newRow.className = 'batch-row';
    newRow.innerHTML = `
        <td>
            <input type="text" class="form-control" name="name[]" placeholder="输入姓名" />
        </td>
        <td>
            <input type="text" class="form-control" name="work_id[]" placeholder="输入工号" />
        </td>
        <td>
            <input type="text" class="form-control" name="dept[]" placeholder="输入部门" />
        </td>
        <td>
            <input type="password" class="form-control" name="password[]" placeholder="至少6字符" />
        </td>
        <td style="text-align: center; vertical-align: middle;">
            <button type="button" class="btn btn-sm btn-danger" onclick="removeRow(this)">
                <svg class="icon-sm" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                    <path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M19 7l-.867 12.142A2 2 0 0116.138 21H7.862a2 2 0 01-1.995-1.858L5 7m5 4v6m4-6v6m1-10V4a1 1 0 00-1-1h-4a1 1 0 00-1 1v3M4 7h16" />
                </svg>
            </button>
        </td>
    `;
    tbody.appendChild(newRow);
}

function removeRow(button) {
    const tbody = document.getElementById('batchTableBody');
    // 至少保留一行
    if (tbody.querySelectorAll('.batch-row').length > 1) {
        button.closest('tr').remove();
    } else {
        alert('至少需要保留一行');
    }
}

// 导出到全局
window.Utils = Utils;
window.addRow = addRow;
window.removeRow = removeRow;