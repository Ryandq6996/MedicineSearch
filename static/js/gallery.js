/**
 * 藥物查詢系統 - 圖片畫廊相關 JavaScript
 */

document.addEventListener('DOMContentLoaded', function() {
    // 圖片載入錯誤處理函數
    const handleImageError = function(img) {
        if (!img) return;
        
        img.onerror = function() {
            console.log('圖片載入失敗:', this.src);
            
            // 檢查是否有備選圖片源
            const backupSrc = this.getAttribute('data-backup-src');
            const previewSrc = this.getAttribute('data-preview-src');
            const thumbnailSrc = this.getAttribute('data-thumbnail-src');
            
            // 先嘗試備選圖片
            if (backupSrc && !this.getAttribute('tried-backup')) {
                console.log('嘗試載入備選圖片:', backupSrc);
                this.setAttribute('tried-backup', 'true');
                this.src = backupSrc;
                return;
            }
            
            // 再嘗試預覽圖
            if (previewSrc && !this.getAttribute('tried-preview')) {
                console.log('嘗試載入預覽圖:', previewSrc);
                this.setAttribute('tried-preview', 'true');
                this.src = previewSrc;
                return;
            }
            
            // 再嘗試縮略圖
            if (thumbnailSrc && !this.getAttribute('tried-thumbnail')) {
                console.log('嘗試載入縮略圖:', thumbnailSrc);
                this.setAttribute('tried-thumbnail', 'true');
                this.src = thumbnailSrc;
                return;
            }
            
            // 如果都失敗，使用佔位圖片
            this.src = 'https://via.placeholder.com/400x300?text=圖片載入失敗';
            this.alt = '圖片載入失敗: ' + this.alt;
            this.style.border = '1px solid #f55';
            this.style.backgroundColor = '#222';
            this.style.padding = '10px';
            
            // 找到父元素並添加提示
            const parent = this.closest('.medicine-thumbnail') || this.parentElement;
            if (parent) {
                const errorMsg = document.createElement('div');
                errorMsg.className = 'text-danger mt-2 small';
                errorMsg.innerHTML = '<i class="fas fa-exclamation-triangle"></i> 圖片載入失敗，請點擊"開啟原圖"或"查看原始檔案"按鈕';
                parent.appendChild(errorMsg);
            }
        };
    };

    // 處理所有藥物圖片
    const medicineImages = document.querySelectorAll('.medicine-image');
    console.log('找到', medicineImages.length, '個藥物圖片');
    
    medicineImages.forEach((img, index) => {
        console.log(`處理第 ${index+1} 個圖片:`, img.alt);
        
        // 儲存所有可能的圖片來源
        const originalSrc = img.getAttribute('data-original-src');
        const backupSrc = img.getAttribute('data-backup-src');
        const previewSrc = img.getAttribute('data-preview-src');
        
        if (originalSrc) img.setAttribute('data-original-src', originalSrc);
        if (backupSrc) img.setAttribute('data-backup-src', backupSrc);
        if (previewSrc) img.setAttribute('data-preview-src', previewSrc);
        
        // 添加錯誤處理
        handleImageError(img);
        
        // 添加圖片載入完成處理
        img.onload = function() {
            console.log('圖片載入成功:', this.src);
            this.classList.add('loaded');
            // 找到父元素並標記成功
            const parent = this.closest('.medicine-thumbnail') || this.parentElement;
            if (parent) {
                parent.classList.add('load-success');
            }
        };
        
        // 添加點擊放大效果 (如果沒有 lightbox)
        const parent = img.parentElement;
        if (parent && parent.tagName === 'A' && !parent.hasAttribute('data-lightbox')) {
            parent.addEventListener('click', function(e) {
                console.log('點擊圖片:', img.alt);
                
                // 如果圖片載入失敗，嘗試使用其他源
                if (!img.classList.contains('loaded')) {
                    const backupSrc = img.getAttribute('data-backup-src');
                    if (backupSrc) {
                        e.preventDefault();
                        console.log('使用備選圖片打開:', backupSrc);
                        window.open(backupSrc, '_blank');
                        return;
                    }
                }
                
                // 如果沒有 lightbox 屬性，手動處理
                if (!this.hasAttribute('data-lightbox')) {
                    e.preventDefault();
                    
                    // 嘗試使用 lightbox
                    if (typeof lightbox !== 'undefined') {
                        console.log('使用 lightbox 顯示:', img.src);
                        const newLink = document.createElement('a');
                        newLink.href = img.src;
                        newLink.setAttribute('data-lightbox', 'medicine-gallery');
                        newLink.setAttribute('data-title', img.alt);
                        document.body.appendChild(newLink);
                        newLink.click();
                        setTimeout(() => document.body.removeChild(newLink), 100);
                    } else {
                        // 如果 lightbox 未加載，使用新窗口打開
                        console.log('新窗口打開圖片:', img.src);
                        window.open(img.src, '_blank');
                    }
                }
            });
        }
    });
    
    // 為藥物縮略圖添加懸停效果
    const medicineThumbnails = document.querySelectorAll('.medicine-thumbnail');
    medicineThumbnails.forEach(thumbnail => {
        // 添加滑鼠懸停效果
        thumbnail.addEventListener('mouseenter', function() {
            this.style.opacity = '0.9';
            this.style.transform = 'scale(1.02)';
            this.style.transition = 'all 0.3s ease';
        });
        
        thumbnail.addEventListener('mouseleave', function() {
            this.style.opacity = '1';
            this.style.transform = 'scale(1)';
            this.style.transition = 'all 0.3s ease';
        });
    });
    
    // 延遲載入圖片優化
    const lazyLoadImages = function() {
        const lazyImages = document.querySelectorAll('img[data-src]');
        
        lazyImages.forEach(img => {
            if (isElementInViewport(img)) {
                console.log('延遲載入圖片:', img.getAttribute('data-src'));
                img.src = img.getAttribute('data-src');
                img.removeAttribute('data-src');
                handleImageError(img);
            }
        });
    };
    
    // 判斷元素是否在可視範圍內
    function isElementInViewport(el) {
        const rect = el.getBoundingClientRect();
        return (
            rect.top >= 0 &&
            rect.left >= 0 &&
            rect.bottom <= (window.innerHeight || document.documentElement.clientHeight) &&
            rect.right <= (window.innerWidth || document.documentElement.clientWidth)
        );
    }
    
    // 初始檢查
    lazyLoadImages();
    
    // 滾動時檢查
    window.addEventListener('scroll', lazyLoadImages);
    window.addEventListener('resize', lazyLoadImages);
    
    // Lightbox 配置
    if (typeof lightbox !== 'undefined') {
        lightbox.option({
            'resizeDuration': 200,
            'wrapAround': true,
            'albumLabel': '圖片 %1 / %2',
            'fadeDuration': 300,
            'imageFadeDuration': 300,
            'fitImagesInViewport': true,
            'alwaysShowNavOnTouchDevices': true,
            'showImageNumberLabel': true
        });
        
        console.log('Lightbox 已初始化');
    } else {
        console.warn('Lightbox 庫未找到，將使用新窗口打開圖片');
    }
    
    // 為下載按鈕添加功能增強
    const downloadButtons = document.querySelectorAll('a[download]');
    downloadButtons.forEach(button => {
        button.addEventListener('click', function(e) {
            console.log('點擊下載按鈕:', this.download);
            
            // 添加 Google Drive 文件下載參數
            if (this.href.includes('drive.google.com') && !this.href.includes('export=download')) {
                e.preventDefault();
                const newUrl = this.href + (this.href.includes('?') ? '&' : '?') + 'export=download';
                console.log('修正下載連結:', newUrl);
                window.location.href = newUrl;
            }
        });
    });
    
    console.log('圖片畫廊 JS 載入完成');
});
