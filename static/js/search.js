/**
 * 藥物查詢系統 - 搜索功能相關 JavaScript
 */

document.addEventListener('DOMContentLoaded', function() {
    // 搜索表單提交前驗證
    const searchForms = document.querySelectorAll('form[action*="search"]');
    
    searchForms.forEach(form => {
        form.addEventListener('submit', function(event) {
            const input = this.querySelector('input[name="keyword"]');
            const keyword = input.value.trim();
            
            if (!keyword) {
                event.preventDefault();
                
                // 添加錯誤樣式
                input.classList.add('is-invalid');
                
                // 如果還沒有錯誤提示，則創建一個
                if (!this.querySelector('.invalid-feedback')) {
                    const feedback = document.createElement('div');
                    feedback.className = 'invalid-feedback';
                    feedback.textContent = '請輸入搜索關鍵字';
                    input.parentNode.appendChild(feedback);
                }
                
                // 2秒後移除錯誤樣式
                setTimeout(() => {
                    input.classList.remove('is-invalid');
                }, 2000);
                
                return false;
            }
            
            // 移除任何可能存在的錯誤樣式
            input.classList.remove('is-invalid');
            return true;
        });
    });
    
    // 監聽搜索輸入框，實時移除錯誤樣式
    const searchInputs = document.querySelectorAll('input[name="keyword"]');
    searchInputs.forEach(input => {
        input.addEventListener('input', function() {
            if (this.value.trim()) {
                this.classList.remove('is-invalid');
            }
        });
    });
    
    // 在搜索例子上添加點擊事件追蹤
    const searchExamples = document.querySelectorAll('a[href*="search"]');
    searchExamples.forEach(example => {
        example.addEventListener('click', function() {
            const keyword = this.textContent.trim();
            console.log(`搜索示例點擊: ${keyword}`);
        });
    });
});
