import os
import logging
from flask import Flask, render_template, request, redirect, url_for, session, flash, jsonify, Response
from werkzeug.middleware.proxy_fix import ProxyFix

# 設定日誌
logging.basicConfig(level=logging.DEBUG)

# 創建應用
app = Flask(__name__)
app.secret_key = os.environ.get("SESSION_SECRET")
# 加強 HTTPS 支持，處理 Replit 部署環境
app.wsgi_app = ProxyFix(app.wsgi_app, x_proto=1, x_host=1, x_port=1, x_prefix=1)

# 強制 HTTPS 重定向（僅在生產環境）
@app.before_request
def before_request():
    # 跳過 localhost、127.0.0.1、0.0.0.0 的重定向（開發環境）
    if any(h in request.host for h in ['localhost', '127.0.0.1', '0.0.0.0']):
        return None
    
    # ProxyFix 中間件已經處理了 X-Forwarded-* 頭，更新了 request.scheme
    # 我們直接信任 ProxyFix 的結果
    # 如果 request.scheme 已經是 'https'，說明請求已經通過 HTTPS（由代理處理）
    if request.scheme == 'https':
        return None
    
    # 如果 ProxyFix 沒有將 scheme 更新為 https，檢查原始的轉發頭
    # 規範化檢查：某些代理可能發送逗號分隔的值（如 "https,http"）
    forwarded_proto = request.headers.get('X-Forwarded-Proto', '').lower()
    forwarded_ssl = request.headers.get('X-Forwarded-SSL', '').lower()
    
    # 如果轉發頭包含 'https'（即使是逗號分隔列表的一部分），認為是安全連接
    if 'https' in forwarded_proto or 'on' in forwarded_ssl:
        return None
    
    # 如果是生產環境且確實使用 HTTP（沒有任何 HTTPS 跡象），重定向到 HTTPS
    # 使用 werkzeug 的工具構建正確的 URL
    from werkzeug.urls import url_parse
    parsed = url_parse(request.url)
    url = parsed.replace(scheme='https').to_url()
    return redirect(url, code=301)

# 檢查必要的環境變量
required_env_vars = ['SESSION_SECRET', 'GOOGLE_DRIVE_CREDENTIALS']
missing_vars = [var for var in required_env_vars if not os.environ.get(var)]
if missing_vars:
    logging.error(f"Missing required environment variables: {', '.join(missing_vars)}")
    raise ValueError(f"Missing required environment variables: {', '.join(missing_vars)}")

# 初始化 Google Drive 服務
drive_service = None
try:
    from google_drive_service import GoogleDriveService
    drive_service = GoogleDriveService()
    logging.info("Google Drive API 服務初始化成功")
except Exception as e:
    logging.error(f"Google Drive API 服務初始化失敗: {str(e)}")
    try:
        from direct_drive_service import DirectDriveService
        drive_service = DirectDriveService()
        logging.info("直接連結服務初始化成功")
    except Exception as direct_err:
        logging.error(f"直接連結服務初始化也失敗: {str(direct_err)}")
        raise

@app.route('/')
def index():
    """渲染首頁"""
    # 獲取「藥氣」根資料夾下的主要資料夾：臟腑和症狀
    main_folders = []
    root_folder_id = '1e7LqFZ83zNwg9KBfpeuzQycghm6F4OmN'
    
    # 預設資料夾 ID（從 Google Drive 查詢獲得）
    default_folders = [
        {
            'id': '1Mo4BIS526HtRNkRocPEqXEQ8_ocLkstv',
            'name': '臟腑',
            'description': '器官相關藥物分類'
        },
        {
            'id': '1Up76LKWSmJ60qyQzauF916EJP4urQv70',
            'name': '症狀',
            'description': '病症相關藥物分類'
        }
    ]
    
    if drive_service is not None:
        try:
            if hasattr(drive_service, 'service'):
                # 使用 GoogleDriveService（完整 API）
                try:
                    # 只獲取根資料夾下的直接子資料夾（臟腑、症狀等）
                    query = f"mimeType = 'application/vnd.google-apps.folder' and '{root_folder_id}' in parents and trashed = false"
                    response = drive_service.service.files().list(
                        q=query,
                        spaces='drive',
                        fields='files(id, name, description)',
                        pageSize=50
                    ).execute()
                    all_folders = response.get('files', [])
                    
                    # 只保留「臟腑」和「症狀」資料夾
                    for folder in all_folders:
                        folder_name = folder.get('name', '')
                        if folder_name in ['臟腑', '症狀']:
                            main_folders.append(folder)
                    
                    # 如果 API 查詢成功但沒有找到資料夾，使用預設列表
                    if not main_folders:
                        logging.warning("API 查詢未找到主資料夾，使用預設列表")
                        main_folders = default_folders
                    else:
                        logging.info(f"首頁顯示主資料夾: {[f.get('name') for f in main_folders]}")
                except Exception as api_err:
                    logging.error(f"獲取資料夾出錯: {str(api_err)}，使用預設列表")
                    main_folders = default_folders
            else:
                # 使用 DirectDriveService 或其他回退服務
                # 提供固定的主資料夾列表（使用真實 ID）
                main_folders = default_folders
                logging.info(f"使用回退服務，顯示預設主資料夾: {[f['name'] for f in main_folders]}")
        except Exception as e:
            logging.error(f"獲取主資料夾時出錯: {str(e)}，使用預設列表")
            main_folders = default_folders
    else:
        # drive_service 未初始化，使用預設列表
        main_folders = default_folders
        logging.warning("Drive 服務未初始化，使用預設主資料夾列表")
    
    return render_template('index.html', main_folders=main_folders)

@app.route('/test-display')
def test_display():
    """靜態藥物圖片和檔案名稱測試頁面"""
    return render_template('test_display.html')

@app.route('/search', methods=['GET', 'POST'])
def search():
    """處理搜索請求"""
    # 關鍵字別名映射，用於處理常見的簡繁體和縮寫變體
    keyword_aliases = {
        # 心臟的簡繁體和常見縮寫
        '心脏': '心',
        '心脏病': '心',
        '心臟病': '心',
        '心臟': '心',
        '心臓': '心',
        # 肺部的簡繁體和常見縮寫
        '肺部': '肺',
        # 肝臟的簡繁體和常見縮寫
        '肝脏': '肝',
        '肝臟': '肝',
        '肝臓': '肝',
        # 脾臟的簡繁體和常見縮寫
        '脾脏': '脾',
        '脾臟': '脾',
        '脾臓': '脾',
        # 腎臟的簡繁體和常見縮寫
        '腎脏': '腎',
        '腎臟': '腎',
        '腎臓': '腎',
        # 胃的簡繁體和常見縮寫
        '胃部': '胃',
        # 膽的簡繁體和常見縮寫
        '膽囊': '膽',
        '胆囊': '膽',
        '胆': '膽'
    }
    
    if request.method == 'POST':
        keyword = request.form.get('keyword', '')
        # 檢查是否為檔案名搜尋
        search_type = request.form.get('search_type', 'folder')
        
        # 檢查是否有別名映射，如有則使用映射後的關鍵字
        if keyword in keyword_aliases:
            original_keyword = keyword
            keyword = keyword_aliases[keyword]
            logging.info(f"關鍵字別名映射: '{original_keyword}' → '{keyword}'")
        
        if search_type == 'filename':
            return redirect(url_for('search_by_filename', keyword=keyword))
        else:
            return redirect(url_for('search_results', keyword=keyword))
    
    # 如果是 GET 請求，獲取 URL 中的關鍵字
    keyword = request.args.get('keyword', '')
    
    # 檢查是否有別名映射，如有則使用映射後的關鍵字
    if keyword in keyword_aliases:
        original_keyword = keyword
        keyword = keyword_aliases[keyword]
        logging.info(f"關鍵字別名映射: '{original_keyword}' → '{keyword}'")
    
    if keyword:
        return redirect(url_for('search_results', keyword=keyword))
    
    return redirect(url_for('index'))

@app.route('/search_by_filename')
def search_by_filename():
    """檔名搜尋結果頁面"""
    keyword = request.args.get('keyword', '')
    if not keyword:
        flash('請輸入搜索關鍵字', 'warning')
        return redirect(url_for('index'))
    
    if drive_service is None:
        flash('Google Drive 服務未初始化，請聯繫管理員', 'danger')
        return render_template('search_by_filename.html', keyword=keyword, files=[], error=True)
    
    try:
        # 通過檔名直接搜尋檔案
        files = drive_service.find_files_by_name(keyword)
        
        if not files:
            flash(f'未找到檔名包含 "{keyword}" 的藥物圖片', 'info')
            return render_template('search_by_filename.html', keyword=keyword, files=[])
        
        # 為每個檔案添加直接 API 圖片連結
        for file in files:
            file['direct_image_url'] = url_for('get_image', file_id=file['id'])
        
        return render_template('search_by_filename.html', keyword=keyword, files=files)
        
    except Exception as e:
        logging.error(f"檔名搜尋過程中發生錯誤: {str(e)}")
        flash(f'搜尋過程中發生錯誤: {str(e)}', 'danger')
        return render_template('search_by_filename.html', keyword=keyword, files=[], error=True)

@app.route('/search_results')
def search_results():
    """顯示搜索結果"""
    keyword = request.args.get('keyword', '')
    if not keyword:
        flash('請輸入搜索關鍵字', 'warning')
        return redirect(url_for('index'))
    
    if drive_service is None:
        flash('Google Drive 服務未初始化，請聯繫管理員', 'danger')
        return render_template('search_results.html', keyword=keyword, results=[], error=True)
    
    try:
        # 搜索符合關鍵字的資料夾
        folders = drive_service.find_folders_by_keyword(keyword)
        
        if not folders:
            flash(f'未找到與 "{keyword}" 相關的藥物資料夾', 'info')
            return render_template('search_results.html', keyword=keyword, results=[])
        
        # 從這些資料夾中獲取藥物信息和圖片
        results = []
        for folder in folders:
            medicine_files = drive_service.get_files_from_folder(folder['id'])
            
            # 為每個藥物添加直接 API 圖片連結
            for medicine in medicine_files:
                medicine['direct_image_url'] = url_for('get_image', file_id=medicine['id'])
                
                # 如果檔案名是簡體中文，添加繁體中文版本用於顯示
                if hasattr(drive_service, 's2t') and medicine.get('name'):
                    traditional_name = drive_service.s2t.convert(medicine['name'])
                    if traditional_name != medicine['name']:
                        medicine['traditional_name'] = traditional_name
                        logging.info(f"將藥物檔案名 '{medicine['name']}' 轉換為繁體: '{traditional_name}'")
                
            if medicine_files:
                folder_medicines = {
                    'folder_name': folder['name'],
                    'folder_id': folder['id'],
                    'medicines': medicine_files
                }
                results.append(folder_medicines)
        
        return render_template('search_results.html', keyword=keyword, results=results)
        
    except Exception as e:
        logging.error(f"搜索過程中發生錯誤: {str(e)}")
        flash(f'搜索過程中發生錯誤: {str(e)}', 'danger')
        return render_template('search_results.html', keyword=keyword, results=[], error=True)

@app.route('/medicine/<file_id>')
def medicine_detail(file_id):
    """顯示藥物詳細信息"""
    if drive_service is None:
        flash('Google Drive 服務未初始化，請聯繫管理員', 'danger')
        return redirect(url_for('index'))
    
    try:
        # 獲取藥物詳細信息
        medicine_info = drive_service.get_file_info(file_id)
        if not medicine_info:
            flash('無法獲取藥物信息', 'warning')
            return redirect(url_for('index'))
        
        # 獲取圖片連結 (多種格式)
        image_links = drive_service.get_file_content_link(file_id)
        
        # 將圖片連結合併到藥物信息中
        if isinstance(image_links, dict):
            for key, value in image_links.items():
                medicine_info[key] = value
        
        # 添加直接圖片 API 連結
        medicine_info['direct_image_url'] = url_for('get_image', file_id=file_id)
        
        # 如果檔案名是簡體中文，添加繁體中文版本用於顯示
        if hasattr(drive_service, 's2t') and medicine_info.get('name'):
            traditional_name = drive_service.s2t.convert(medicine_info['name'])
            if traditional_name != medicine_info['name']:
                medicine_info['traditional_name'] = traditional_name
                logging.info(f"將藥物檔案名 '{medicine_info['name']}' 轉換為繁體: '{traditional_name}'")
        
        return render_template('medicine_detail.html', medicine=medicine_info)
        
    except Exception as e:
        logging.error(f"獲取藥物詳細信息時發生錯誤: {str(e)}")
        flash(f'獲取藥物詳細信息時發生錯誤: {str(e)}', 'danger')
        return redirect(url_for('index'))

@app.route('/folder/<folder_id>')
def view_folder(folder_id):
    """
    查看資料夾內容，包括子資料夾和圖片檔案
    """
    if drive_service is None:
        flash('Google Drive 服務未初始化，請聯繫管理員', 'danger')
        return redirect(url_for('index'))
    
    try:
        # 獲取資料夾元數據
        folder_metadata = drive_service.get_folder_metadata(folder_id)
        
        if not folder_metadata:
            flash(f'找不到指定的資料夾或無權限訪問', 'warning')
            return redirect(url_for('index'))
        
        # 獲取資料夾名稱（優先使用繁體）
        folder_name = folder_metadata.get('traditional_name') or folder_metadata.get('name', '未知資料夾')
        
        # 獲取子資料夾列表
        child_folders = drive_service.list_child_folders(folder_id)
        
        # 獲取圖片列表
        images = drive_service.get_files_from_folder(folder_id)
        
        # 為每個圖片添加直接 API 圖片連結
        for image in images:
            image['direct_image_url'] = url_for('get_image', file_id=image['id'])
            
            # 如果檔案名是簡體中文，添加繁體中文版本用於顯示
            if hasattr(drive_service, 's2t') and image.get('name'):
                traditional_name = drive_service.s2t.convert(image['name'])
                if traditional_name != image['name']:
                    image['traditional_name'] = traditional_name
        
        # 構建面包屑導航
        breadcrumbs = []
        current_folder_id = folder_id
        max_depth = 10  # 防止無限循環
        depth = 0
        
        while current_folder_id and depth < max_depth:
            current_metadata = drive_service.get_folder_metadata(current_folder_id)
            
            if not current_metadata:
                break
            
            # 添加到面包屑（稍後會反轉）
            crumb_name = current_metadata.get('traditional_name') or current_metadata.get('name', '未知')
            breadcrumbs.append({
                'id': current_folder_id,
                'name': crumb_name
            })
            
            # 如果到達根資料夾或沒有父資料夾，停止
            parents = current_metadata.get('parents', [])
            if not parents or current_folder_id == drive_service.root_folder_id:
                break
            
            current_folder_id = parents[0]
            depth += 1
        
        # 反轉面包屑順序（從根到當前）
        breadcrumbs.reverse()
        
        logging.info(f"資料夾 {folder_id} 包含 {len(child_folders)} 個子資料夾和 {len(images)} 張圖片")
        
        return render_template(
            'folder_view.html',
            folder=folder_metadata,
            folder_name=folder_name,
            child_folders=child_folders,
            images=images,
            breadcrumbs=breadcrumbs
        )
        
    except Exception as e:
        logging.error(f"查看資料夾時發生錯誤: {str(e)}")
        flash(f'查看資料夾時發生錯誤: {str(e)}', 'danger')
        return redirect(url_for('index'))
        
@app.route('/api/image/<file_id>')
def get_image(file_id):
    """直接通過 API 提供圖片內容"""
    if drive_service is None:
        return "Google Drive 服務未初始化", 503
    
    try:
        # 獲取文件詳細信息
        file_info = drive_service.get_file_info(file_id)
        if not file_info:
            return "找不到指定的圖片", 404
            
        # 獲取文件 MIME 類型
        mime_type = file_info.get('mimeType', 'image/jpeg')
        
        # 通過 API 直接下載圖片內容
        file_content = drive_service.download_file_content(file_id)
        
        if file_content:
            logging.info(f"成功獲取圖片 {file_id} 內容，大小: {len(file_content)} 字節")
            
            # 直接返回二進制圖片數據，並設置正確的 MIME 類型
            return Response(file_content, mimetype=mime_type)
        else:
            logging.warning(f"無法獲取圖片 {file_id} 內容")
            return "無法獲取圖片內容", 500
            
    except Exception as e:
        logging.error(f"API獲取圖片時發生錯誤: {str(e)}")
        return f"獲取圖片時發生錯誤: {str(e)}", 500

@app.errorhandler(404)
def page_not_found(e):
    """處理 404 錯誤"""
    return render_template('index.html', error="頁面未找到"), 404

@app.errorhandler(500)
def internal_server_error(e):
    """處理 500 錯誤"""
    return render_template('index.html', error="伺服器內部錯誤"), 500

if __name__ == '__main__':
    app.run(host='0.0.0.0', port=5000, debug=True)
