import os
import io
import json
import logging
from googleapiclient.discovery import build
from google.oauth2 import service_account
from googleapiclient.http import MediaIoBaseDownload
from opencc import OpenCC

class GoogleDriveService:
    """
    Google Drive API 服務類，處理與 Google Drive 的所有交互
    """
    
    def __init__(self, root_folder_id='1e7LqFZ83zNwg9KBfpeuzQycghm6F4OmN'):
        """
        初始化 Google Drive 服務
        
        Args:
            root_folder_id (str): 藥物資料夾的根目錄 ID，所有搜索都限定在此資料夾下
        """
        try:
            # 設定根資料夾 ID
            self.root_folder_id = root_folder_id
            
            # 初始化繁簡轉換器
            self.t2s = OpenCC('tw2s')  # 繁體轉簡體
            self.s2t = OpenCC('s2tw')  # 簡體轉繁體
            
            # 初始化資料夾名稱緩存（用於減少 API 調用）
            self.folder_name_cache = {}
            
            # 初始化根資料夾下所有子資料夾 ID 的緩存（用於限制搜索範圍）
            self._all_folder_ids_cache = None
            self._cache_initialized = False
            
            # 嘗試從環境變量獲取憑證信息
            creds_json = os.environ.get('GOOGLE_DRIVE_CREDENTIALS')
            
            # 詳細記錄憑證格式（不記錄具體內容）
            if not creds_json:
                logging.warning("Missing GOOGLE_DRIVE_CREDENTIALS environment variable")
                raise ValueError("GOOGLE_DRIVE_CREDENTIALS environment variable is required")
            
            logging.info("Found Google Drive credentials in environment")
            
            # 嘗試使用環境變量中的 JSON 字符串
            try:
                # 嘗試直接轉換 JSON 字符串
                creds_dict = json.loads(creds_json)
                credentials = service_account.Credentials.from_service_account_info(
                    creds_dict,
                    scopes=['https://www.googleapis.com/auth/drive.readonly']
                )
                logging.info("成功解析環境變量中的 JSON 憑證")
            except json.JSONDecodeError as je:
                logging.error(f"JSON 解析錯誤: {str(je)}")
                # 嘗試處理可能的轉義問題
                logging.info("嘗試處理特殊格式的憑證")
                
                # 嘗試檢查是否只是簡單的 ID 而不是完整的 JSON
                if not creds_json.startswith('{') and not creds_json.startswith('['):
                    logging.info("檢測到憑證可能只是一個 ID 或令牌，而不是完整的 JSON")
                    logging.warning("請設置完整的服務帳號 JSON 憑證")
                    raise ValueError("環境變量 GOOGLE_DRIVE_CREDENTIALS 不是有效的 JSON 格式")
                
                # 嘗試移除多餘的轉義字符
                cleaned_json = creds_json.replace('\\"', '"').replace('\\\\', '\\')
                if cleaned_json.startswith('"') and cleaned_json.endswith('"'):
                    # 移除首尾的引號
                    cleaned_json = cleaned_json[1:-1]
                
                # 再次嘗試解析
                try:
                    creds_dict = json.loads(cleaned_json)
                    credentials = service_account.Credentials.from_service_account_info(
                        creds_dict,
                        scopes=['https://www.googleapis.com/auth/drive.readonly']
                    )
                    logging.info("成功處理清理後的 JSON 憑證")
                except json.JSONDecodeError as je2:
                    logging.error(f"清理後的 JSON 仍然無法解析: {str(je2)}")
                    # 嘗試回退到憑證文件
                    logging.warning("環境變量中的憑證無效，嘗試使用備用憑證文件")
                    if os.path.exists('static/credentials.json'):
                        credentials = service_account.Credentials.from_service_account_file(
                            'static/credentials.json',
                            scopes=['https://www.googleapis.com/auth/drive.readonly']
                        )
                        logging.info("成功使用備用憑證文件")
                    else:
                        logging.error("找不到備用憑證文件")
                        raise FileNotFoundError("找不到 Google Drive 憑證文件")
            
            self.service = build('drive', 'v3', credentials=credentials)
            logging.info("Google Drive 服務初始化成功")
        except Exception as e:
            logging.error(f"Google Drive 服務初始化失敗: {str(e)}")
            raise
    
    def find_folders_by_keyword(self, keyword):
        """
        根據關鍵字查找資料夾，搜索根資料夾下所有層級，支持繁簡中文轉換
        
        Args:
            keyword (str): 搜索關鍵字
            
        Returns:
            list: 包含符合關鍵字的資料夾列表
        """
        try:
            # 將搜尋關鍵字轉換為簡體中文
            simplified_keyword = self.t2s.convert(keyword)
            logging.info(f"資料夾搜索 - 繁體: '{keyword}', 簡體: '{simplified_keyword}'")
            
            # 遞迴獲取根資料夾下所有子資料夾（包括多層嵌套）
            all_folder_ids = self._get_all_subfolders(self.root_folder_id)
            all_folder_ids.append(self.root_folder_id)  # 也包括根資料夾本身
            
            logging.info(f"在 {len(all_folder_ids)} 個資料夾（含嵌套）中搜索匹配的資料夾")
            
            # 構建父資料夾查詢條件：搜索所有層級下符合關鍵字的資料夾
            parent_query = " or ".join([f"'{fid}' in parents" for fid in all_folder_ids])
            base_query = f"mimeType = 'application/vnd.google-apps.folder' and ({parent_query}) and trashed = false"
            
            # 用繁體關鍵字搜尋
            query = f"{base_query} and name contains '{keyword}'"
            folders = self._search_folders(query)
            logging.info(f"繁體關鍵字找到 {len(folders)} 個資料夾")
            
            # 如果繁簡不同，用簡體關鍵字再搜尋
            if simplified_keyword != keyword:
                query = f"{base_query} and name contains '{simplified_keyword}'"
                simplified_folders = self._search_folders(query)
                logging.info(f"簡體關鍵字找到 {len(simplified_folders)} 個資料夾")
                
                # 合併結果，去除重複
                folder_ids_set = {folder['id'] for folder in folders}
                for folder in simplified_folders:
                    if folder['id'] not in folder_ids_set:
                        folders.append(folder)
            
            logging.info(f"資料夾搜索完成，共找到 {len(folders)} 個結果")
            return folders
        except Exception as e:
            logging.error(f"資料夾搜索錯誤: {str(e)}")
            raise
    
    def _search_folders(self, query):
        """
        執行資料夾搜索查詢的輔助方法
        
        Args:
            query (str): Google Drive API 查詢字符串
            
        Returns:
            list: 資料夾列表
        """
        try:
            response = self.service.files().list(
                q=query,
                spaces='drive',
                fields='files(id, name, description)',
                pageSize=50
            ).execute()
            return response.get('files', [])
        except Exception as e:
            logging.error(f"執行資料夾查詢失敗: {str(e)}")
            return []
    
    def get_files_from_folder(self, folder_id):
        """
        獲取指定資料夾中的所有圖片檔案
        
        Args:
            folder_id (str): 資料夾 ID
            
        Returns:
            list: 資料夾中的圖片檔案列表
        """
        try:
            # 圖片 MIME 類型
            image_mime_types = [
                'image/jpeg',
                'image/png',
                'image/gif',
                'image/svg+xml',
                'image/webp',
                'image/bmp',
                'image/tiff'
            ]
            
            # 構建 MIME 類型查詢字符串
            mime_query = " or ".join([f"mimeType='{mime}'" for mime in image_mime_types])
            
            query = f"'{folder_id}' in parents and ({mime_query}) and trashed = false"
            
            response = self.service.files().list(
                q=query,
                spaces='drive',
                fields='files(id, name, description, mimeType, createdTime, modifiedTime)',
                pageSize=100
            ).execute()
            
            files = response.get('files', [])
            logging.info(f"從資料夾 {folder_id} 中找到 {len(files)} 個檔案")
            
            # 為每個檔案添加訪問 URL
            for file in files:
                # 文件瀏覽連結
                file['webViewLink'] = f"https://drive.google.com/file/d/{file['id']}/view"
                
                # 使用多種縮略圖 URL 格式，提高兼容性
                file['thumbnailLink'] = f"https://drive.google.com/thumbnail?id={file['id']}&sz=w400-h300"
                
                # 提供多種直接訪問圖片的 URL 格式
                # 方法1: 使用 uc 導出方式
                file['imageUrl'] = f"https://drive.google.com/uc?id={file['id']}&export=download"
                
                # 方法2: 直接使用瀏覽預覽圖
                file['previewUrl'] = f"https://drive.google.com/file/d/{file['id']}/preview"
                
                # 方法3: 使用縮略圖作為備選圖片
                file['backupImageUrl'] = f"https://drive.google.com/thumbnail?id={file['id']}&sz=w800-h600"
                
                # 將檔案名加入到圖片 alt 屬性供顯示
                if 'name' not in file or not file['name']:
                    file['name'] = f"藥物圖片_{file['id'][-6:]}"
            
            return files
        except Exception as e:
            logging.error(f"獲取資料夾檔案時發生錯誤: {str(e)}")
            raise
    
    def get_file_info(self, file_id):
        """
        獲取檔案的詳細信息
        
        Args:
            file_id (str): 檔案 ID
            
        Returns:
            dict: 檔案詳細信息
        """
        try:
            file = self.service.files().get(
                fileId=file_id,
                fields='id, name, description, mimeType, createdTime, modifiedTime, parents'
            ).execute()
            
            # 獲取父資料夾名稱
            if 'parents' in file and file['parents']:
                parent_id = file['parents'][0]
                parent = self.service.files().get(fileId=parent_id, fields='name').execute()
                file['parentName'] = parent.get('name', '未知資料夾')
                file['parentId'] = parent_id
            else:
                file['parentName'] = '未知資料夾'
                file['parentId'] = ''
            
            # 添加網頁瀏覽連結
            file['webViewLink'] = f"https://drive.google.com/file/d/{file_id}/view"
            
            # 添加多種圖片 URL 格式
            # 縮略圖連結
            file['thumbnailLink'] = f"https://drive.google.com/thumbnail?id={file_id}&sz=w400-h300"
            
            # 高解析度圖片 URL (方法1)
            file['imageUrl'] = f"https://drive.google.com/uc?id={file_id}&export=download"
            
            # 預覽圖 URL (方法2)
            file['previewUrl'] = f"https://drive.google.com/file/d/{file_id}/preview"
            
            # 備用圖片 URL (方法3)
            file['backupImageUrl'] = f"https://drive.google.com/thumbnail?id={file_id}&sz=w800-h600"
            
            logging.info(f"獲取檔案 {file_id} 的信息成功")
            return file
        except Exception as e:
            logging.error(f"獲取檔案信息時發生錯誤: {str(e)}")
            raise
    
    def get_file_content_link(self, file_id):
        """
        獲取檔案的內容連結
        
        Args:
            file_id (str): 檔案 ID
            
        Returns:
            dict: 包含多種檔案內容連結
        """
        try:
            # 提供多種檔案訪問方式，以提高兼容性
            links = {
                # 下載方式 (最直接)
                'downloadUrl': f"https://drive.google.com/uc?id={file_id}&export=download",
                # 縮略圖方式 (可能較快，但解析度較低)
                'thumbnailUrl': f"https://drive.google.com/thumbnail?id={file_id}&sz=w800-h600",
                # 預覽方式 (嵌入)
                'previewUrl': f"https://drive.google.com/file/d/{file_id}/preview",
                # 標準查看方式 
                'viewUrl': f"https://drive.google.com/file/d/{file_id}/view",
                # 原始方式 (作為後備)
                'originalUrl': f"https://drive.google.com/uc?id={file_id}"
            }
            
            logging.info(f"生成檔案 {file_id} 的多種訪問連結")
            return links
        except Exception as e:
            logging.error(f"獲取檔案內容連結時發生錯誤: {str(e)}")
            raise
            
    def get_folder_metadata(self, folder_id):
        """
        獲取資料夾的元數據（名稱、描述、父資料夾等）
        
        Args:
            folder_id (str): 資料夾 ID
            
        Returns:
            dict: 資料夾元數據，如果資料夾不存在或無權限則返回 None
        """
        try:
            from googleapiclient.errors import HttpError
            
            folder = self.service.files().get(
                fileId=folder_id,
                fields='id, name, description, parents, modifiedTime, createdTime, trashed'
            ).execute()
            
            # 檢查是否在回收站
            if folder.get('trashed', False):
                logging.warning(f"資料夾 {folder_id} 已被刪除")
                return None
            
            # 將資料夾名稱轉換為繁體中文（如果需要）
            if folder.get('name'):
                traditional_name = self.s2t.convert(folder['name'])
                if traditional_name != folder['name']:
                    folder['traditional_name'] = traditional_name
                    logging.info(f"將資料夾名稱 '{folder['name']}' 轉換為繁體: '{traditional_name}'")
            
            logging.info(f"成功獲取資料夾 {folder_id} 的元數據")
            return folder
            
        except HttpError as e:
            if e.resp.status == 404:
                logging.warning(f"資料夾 {folder_id} 不存在 (404)")
                return None
            elif e.resp.status == 403:
                logging.warning(f"無權限訪問資料夾 {folder_id} (403)")
                return None
            else:
                logging.error(f"獲取資料夾元數據時發生 HTTP 錯誤: {str(e)}")
                raise
        except Exception as e:
            logging.error(f"獲取資料夾元數據時發生錯誤: {str(e)}")
            raise
    
    def list_child_folders(self, folder_id):
        """
        列出指定資料夾下的直接子資料夾（不包括嵌套）
        
        Args:
            folder_id (str): 父資料夾 ID
            
        Returns:
            list: 子資料夾列表，每個元素包含 id, name, description
        """
        try:
            from googleapiclient.errors import HttpError
            
            child_folders = []
            page_token = None
            max_pages = 10  # 防護措施，最多獲取 10 頁（1000 個資料夾）
            pages_fetched = 0
            
            while True:
                # 查詢條件：資料夾類型、父資料夾、未刪除
                query = f"mimeType = 'application/vnd.google-apps.folder' and '{folder_id}' in parents and trashed = false"
                
                response = self.service.files().list(
                    q=query,
                    spaces='drive',
                    fields='nextPageToken, files(id, name, description)',
                    pageSize=100,
                    pageToken=page_token
                ).execute()
                
                folders = response.get('files', [])
                
                # 將資料夾名稱轉換為繁體中文（如果需要）
                for folder in folders:
                    if folder.get('name'):
                        traditional_name = self.s2t.convert(folder['name'])
                        if traditional_name != folder['name']:
                            folder['traditional_name'] = traditional_name
                
                child_folders.extend(folders)
                
                page_token = response.get('nextPageToken')
                pages_fetched += 1
                
                # 如果沒有更多頁面或達到最大頁數限制，退出循環
                if not page_token or pages_fetched >= max_pages:
                    break
            
            logging.info(f"資料夾 {folder_id} 包含 {len(child_folders)} 個子資料夾")
            return child_folders
            
        except HttpError as e:
            if e.resp.status == 404:
                logging.warning(f"父資料夾 {folder_id} 不存在 (404)")
                return []
            elif e.resp.status == 403:
                logging.warning(f"無權限訪問資料夾 {folder_id} (403)")
                return []
            else:
                logging.error(f"列出子資料夾時發生 HTTP 錯誤: {str(e)}")
                raise
        except Exception as e:
            logging.error(f"列出子資料夾時發生錯誤: {str(e)}")
            raise
    
    def _get_all_folder_ids_cached(self):
        """
        獲取根資料夾下所有子資料夾 ID（使用緩存）
        首次調用時獲取並緩存，後續調用直接返回緩存結果
        
        Returns:
            list: 所有子資料夾 ID 列表（包括根資料夾本身）
        """
        if self._all_folder_ids_cache is not None:
            logging.debug(f"使用緩存的資料夾 ID（共 {len(self._all_folder_ids_cache)} 個）")
            return self._all_folder_ids_cache
        
        logging.info("首次搜索，正在獲取並緩存所有資料夾 ID...")
        folder_ids = self._get_all_subfolders(self.root_folder_id)
        folder_ids.append(self.root_folder_id)  # 包括根資料夾本身
        
        self._all_folder_ids_cache = folder_ids
        self._cache_initialized = True
        
        logging.info(f"已緩存 {len(folder_ids)} 個資料夾 ID，後續搜索將直接使用緩存")
        return folder_ids
    
    def find_files_by_name(self, keyword):
        """
        通過檔案名關鍵字搜尋檔案（僅圖片），搜索根資料夾下所有層級，支持繁簡中文轉換
        優化版：使用緩存的資料夾 ID 列表來限制搜索範圍
        
        Args:
            keyword (str): 檔案名關鍵字
            
        Returns:
            list: 符合關鍵字的檔案列表
        """
        try:
            # 將搜尋關鍵字轉換為簡體中文
            simplified_keyword = self.t2s.convert(keyword)
            logging.info(f"檔名搜索 - 繁體: '{keyword}', 簡體: '{simplified_keyword}'")
            
            # 獲取所有資料夾 ID（使用緩存）
            all_folder_ids = self._get_all_folder_ids_cached()
            
            # 圖片 MIME 類型
            image_mime_types = ['image/jpeg', 'image/png', 'image/gif', 'image/svg+xml', 
                               'image/webp', 'image/bmp', 'image/tiff']
            mime_query = " or ".join([f"mimeType='{mime}'" for mime in image_mime_types])
            
            # 構建父資料夾查詢條件
            parent_query = " or ".join([f"'{fid}' in parents" for fid in all_folder_ids])
            
            # 限制結果數量，避免超時（最多50個）
            MAX_FILE_RESULTS = 50
            
            # 用繁體關鍵字搜尋（限制在根資料夾範圍內）
            query = f"name contains '{keyword}' and ({mime_query}) and ({parent_query}) and trashed = false"
            files = self._search_files_with_limit(query, MAX_FILE_RESULTS)
            logging.info(f"繁體關鍵字找到 {len(files)} 個檔案")
            
            # 如果繁簡不同，用簡體關鍵字再搜尋（僅當還有剩餘配額時）
            if simplified_keyword != keyword and len(files) < MAX_FILE_RESULTS:
                remaining_limit = MAX_FILE_RESULTS - len(files)
                query = f"name contains '{simplified_keyword}' and ({mime_query}) and ({parent_query}) and trashed = false"
                simplified_files = self._search_files_with_limit(query, remaining_limit)
                logging.info(f"簡體關鍵字找到 {len(simplified_files)} 個檔案")
                
                # 合併結果，去除重複
                file_ids_set = {file['id'] for file in files}
                for file in simplified_files:
                    if file['id'] not in file_ids_set and len(files) < MAX_FILE_RESULTS:
                        files.append(file)
            
            total_found = len(files)
            
            # 為每個檔案添加額外信息
            self._enrich_file_info(files)
            
            logging.info(f"檔名搜索完成，找到並返回 {len(files)} 個結果（最多 {MAX_FILE_RESULTS} 個）")
            return files
            
        except Exception as e:
            logging.error(f"檔名搜索錯誤: {str(e)}")
            raise
    
    def _get_all_subfolders(self, folder_id, visited=None):
        """
        遞迴獲取資料夾下所有子資料夾（包括多層嵌套），支持分頁
        
        Args:
            folder_id (str): 資料夾 ID
            visited (set): 已訪問的資料夾 ID 集合，避免循環引用
            
        Returns:
            list: 所有子資料夾 ID 列表
        """
        if visited is None:
            visited = set()
        
        if folder_id in visited:
            return []
        
        visited.add(folder_id)
        all_subfolders = []
        
        try:
            # 獲取當前資料夾的直接子資料夾（支持分頁）
            query = f"mimeType = 'application/vnd.google-apps.folder' and '{folder_id}' in parents and trashed = false"
            page_token = None
            
            while True:
                # 執行查詢，處理分頁
                response = self.service.files().list(
                    q=query,
                    spaces='drive',
                    fields='files(id), nextPageToken',
                    pageSize=100,
                    pageToken=page_token
                ).execute()
                
                subfolders = response.get('files', [])
                
                # 遞迴獲取每個子資料夾的子資料夾
                for subfolder in subfolders:
                    subfolder_id = subfolder['id']
                    all_subfolders.append(subfolder_id)
                    # 遞迴獲取更深層的子資料夾
                    deeper_folders = self._get_all_subfolders(subfolder_id, visited)
                    all_subfolders.extend(deeper_folders)
                
                # 檢查是否還有更多頁面
                page_token = response.get('nextPageToken')
                if not page_token:
                    break
            
            return all_subfolders
            
        except Exception as e:
            logging.error(f"獲取資料夾 {folder_id} 的子資料夾時出錯: {str(e)}")
            return []
    
    def _search_files(self, query):
        """
        執行檔案搜索查詢的輔助方法
        
        Args:
            query (str): Google Drive API 查詢字符串
            
        Returns:
            list: 檔案列表
        """
        try:
            response = self.service.files().list(
                q=query,
                spaces='drive',
                fields='files(id, name, description, mimeType, createdTime, modifiedTime, parents)',
                pageSize=100
            ).execute()
            return response.get('files', [])
        except Exception as e:
            logging.error(f"執行檔案查詢失敗: {str(e)}")
            return []
    
    def _search_files_with_limit(self, query, limit):
        """
        執行檔案搜索查詢並限制結果數量
        
        Args:
            query (str): Google Drive API 查詢字符串
            limit (int): 最大結果數量
            
        Returns:
            list: 檔案列表（最多 limit 個）
        """
        # 如果 limit <= 0，直接返回空列表
        if limit <= 0:
            logging.warning(f"搜索限制為 {limit}，跳過查詢")
            return []
        
        try:
            # 確保 pageSize 至少為 1，最多為 100
            page_size = max(1, min(limit, 100))
            
            response = self.service.files().list(
                q=query,
                spaces='drive',
                fields='files(id, name, description, mimeType, createdTime, modifiedTime, parents)',
                pageSize=page_size
            ).execute()
            files = response.get('files', [])
            return files[:limit]
        except Exception as e:
            logging.error(f"執行檔案查詢失敗: {str(e)}")
            return []
    
    def _enrich_file_info(self, files):
        """
        為檔案列表添加額外信息（URL、資料夾名稱等）
        批量獲取父資料夾信息，避免逐個 API 調用
        
        Args:
            files (list): 檔案列表
        """
        # 第一步：收集所有需要查詢的父資料夾 ID
        parent_ids = set()
        for file in files:
            if 'parents' in file and file['parents']:
                parent_ids.add(file['parents'][0])
        
        # 第二步：批量獲取父資料夾名稱（使用緩存減少 API 調用）
        parent_names = {}
        if parent_ids:
            try:
                # 分離已緩存和未緩存的資料夾 ID
                uncached_ids = [pid for pid in parent_ids if pid not in self.folder_name_cache]
                
                # 從緩存中獲取已知的資料夾名稱
                for parent_id in parent_ids:
                    if parent_id in self.folder_name_cache:
                        parent_names[parent_id] = self.folder_name_cache[parent_id]
                
                # 只查詢未緩存的資料夾
                if uncached_ids:
                    logging.info(f"需要查詢 {len(uncached_ids)} 個未緩存的資料夾名稱")
                    for parent_id in uncached_ids:
                        try:
                            parent_info = self.service.files().get(fileId=parent_id, fields='name').execute()
                            folder_name = parent_info.get('name', '未知資料夾')
                            parent_names[parent_id] = folder_name
                            # 保存到緩存
                            self.folder_name_cache[parent_id] = folder_name
                        except Exception as e:
                            logging.warning(f"無法獲取資料夾 {parent_id} 名稱: {str(e)}")
                            parent_names[parent_id] = '未知資料夾'
                            self.folder_name_cache[parent_id] = '未知資料夾'
                else:
                    logging.info(f"所有 {len(parent_ids)} 個資料夾名稱都已緩存")
                
                logging.info(f"獲取了 {len(parent_names)} 個父資料夾名稱（{len(parent_ids) - len(uncached_ids)} 個來自緩存）")
            except Exception as e:
                logging.error(f"批量獲取父資料夾信息失敗: {str(e)}")
        
        # 第三步：為每個檔案添加信息
        for file in files:
            try:
                file_id = file['id']
                
                # 添加各種訪問 URL
                file['webViewLink'] = f"https://drive.google.com/file/d/{file_id}/view"
                file['thumbnailLink'] = f"https://drive.google.com/thumbnail?id={file_id}&sz=w400-h300"
                file['imageUrl'] = f"https://drive.google.com/uc?id={file_id}&export=download"
                file['previewUrl'] = f"https://drive.google.com/file/d/{file_id}/preview"
                file['backupImageUrl'] = f"https://drive.google.com/thumbnail?id={file_id}&sz=w800-h600"
                
                # 設置父資料夾信息（使用批量獲取的結果）
                if 'parents' in file and file['parents']:
                    parent_id = file['parents'][0]
                    file['folderName'] = parent_names.get(parent_id, '未知資料夾')
                    file['folderId'] = parent_id
                else:
                    file['folderName'] = '根目錄'
                    file['folderId'] = None
                
                # 簡體轉繁體顯示
                file_name = file.get('name', '')
                traditional_name = self.s2t.convert(file_name)
                if traditional_name != file_name:
                    file['traditional_name'] = traditional_name
                    
            except Exception as e:
                logging.error(f"處理檔案 {file.get('id')} 資訊時出錯: {str(e)}")

    def download_file_content(self, file_id):
        """
        通過 API 直接下載文件內容
        
        Args:
            file_id (str): 文件 ID
            
        Returns:
            bytes: 文件內容的二進制數據
        """
        try:
            request = self.service.files().get_media(fileId=file_id)
            file_content = io.BytesIO()
            downloader = MediaIoBaseDownload(file_content, request)
            
            done = False
            while not done:
                status, done = downloader.next_chunk()
                logging.info(f"下載進度: {int(status.progress() * 100)}%")
            
            logging.info(f"成功通過 API 直接下載文件 {file_id}")
            return file_content.getvalue()
        except Exception as e:
            logging.error(f"下載文件 {file_id} 時發生錯誤: {str(e)}")
            raise
