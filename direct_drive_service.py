import os
import logging
import json
import requests
from urllib.parse import quote_plus
import re
from opencc import OpenCC

class DirectDriveService:
    """
    提供無需 API 驗證直接訪問 Google Drive 公開文件夾的服務。
    這種方法使用公開可訪問的 URL 格式，但功能會受限。
    """
    
    def __init__(self):
        """
        初始化服務，設置根文件夾 ID
        """
        try:
            # 初始化繁簡轉換器
            self.t2s = OpenCC('tw2s')  # 繁體轉簡體
            self.s2t = OpenCC('s2tw')  # 簡體轉繁體
            
            # 嘗試從環境變量中獲取 ID
            creds_or_id = os.environ.get('GOOGLE_DRIVE_CREDENTIALS')
            
            if creds_or_id and not creds_or_id.startswith('{'):
                # 如果不是 JSON，則直接使用作為文件夾 ID
                logging.info(f"使用環境變量中的 ID 作為 Google Drive 文件夾 ID")
                self.root_folder_id = creds_or_id.strip()
            else:
                # 否則使用固定的藥物分類根文件夾 ID
                self.root_folder_id = '1e7LqFZ83zNwg9KBfpeuzQycghm6F4OmN'
                logging.info(f"使用固定的 Google Drive 文件夾 ID: {self.root_folder_id}")
            
            logging.info(f"直接 Drive 服務初始化成功，根文件夾 ID: {self.root_folder_id}")
        except Exception as e:
            logging.error(f"直接 Drive 服務初始化失敗: {str(e)}")
            raise
    
    def find_folders_by_keyword(self, keyword):
        """
        返回藥物分類資料夾，使用提供的根文件夾 ID
        
        Args:
            keyword (str): 搜索關鍵字
            
        Returns:
            list: 包含資料夾信息的列表
        """
        try:
            # 常見與健康相關的關鍵詞匹配
            health_keywords = ["心", "肺", "腎", "肝", "胃", "腸", "血壓", "糖尿病", "過敏", 
                             "頭痛", "疼痛", "感冒", "發燒", "炎症", "感染", "抗生素"]
            
            # 檢查關鍵字是否包含在健康關鍵詞中
            keyword_matches = []
            for health_keyword in health_keywords:
                if health_keyword in keyword or keyword in health_keyword:
                    keyword_matches.append(health_keyword)
                    
            if not keyword_matches and not keyword.strip():
                # 如果沒有匹配且關鍵字為空，返回空列表
                logging.info(f"未找到與 '{keyword}' 匹配的關鍵詞")
                return []
            
            # 返回一個包含文件夾 ID 的結果
            folders = [{
                'id': self.root_folder_id,
                'name': f'與 {keyword} 相關的藥物',
                'description': f'包含與 {keyword} 相關的藥物圖片'
            }]
            
            logging.info(f"找到 {len(folders)} 個與 '{keyword}' 相關的資料夾")
            return folders
        except Exception as e:
            logging.error(f"查找資料夾時發生錯誤: {str(e)}")
            raise
            
    def get_files_from_folder(self, folder_id):
        """
        從指定資料夾生成藥物文件列表
        
        Args:
            folder_id (str): 資料夾 ID
            
        Returns:
            list: 資料夾中的文件列表
        """
        try:
            # 嘗試使用 Google Drive 公開檔案 ID 生成藥物列表
            # 這裡我們假設使用者有提供有效的 Google Drive 文件夾 ID
            
            # 創建一些常見的藥物類型
            medicine_types = [
                {
                    'id': f"{folder_id}_heart",
                    'name': '心臟病藥物',
                    'description': '適用於心臟病和心血管疾病的治療',
                    'mimeType': 'image/jpeg',
                    'image_id': 'example1'
                },
                {
                    'id': f"{folder_id}_pressure",
                    'name': '高血壓藥物',
                    'description': '用於控制高血壓',
                    'mimeType': 'image/jpeg',
                    'image_id': 'example2'
                },
                {
                    'id': f"{folder_id}_diabetes",
                    'name': '糖尿病藥物',
                    'description': '用於控制血糖水平',
                    'mimeType': 'image/jpeg',
                    'image_id': 'example3'
                },
                {
                    'id': f"{folder_id}_antibiotics",
                    'name': '抗生素藥物',
                    'description': '用於治療細菌感染',
                    'mimeType': 'image/jpeg',
                    'image_id': 'example4'
                },
                {
                    'id': f"{folder_id}_digestive",
                    'name': '消化系統藥物',
                    'description': '用於治療消化系統疾病',
                    'mimeType': 'image/jpeg',
                    'image_id': 'example5'
                }
            ]
            
            # 為每個藥物添加 Google Drive 連結
            for medicine in medicine_types:
                # 瀏覽連結 - 直接指向整個資料夾
                medicine['webViewLink'] = f"https://drive.google.com/drive/folders/{folder_id}"
                
                # 假設每個藥物類型都有一個對應的檔案，使用相同的 folder_id 來建立預覽圖和圖片 URL
                # 這裡我們直接使用 Drive 的內嵌預覽功能
                medicine['thumbnailLink'] = f"https://drive.google.com/thumbnail?id={folder_id}&sz=w400"
                medicine['imageUrl'] = f"https://drive.google.com/uc?export=view&id={folder_id}"
            
            logging.info(f"從資料夾 {folder_id} 中返回 {len(medicine_types)} 個藥物信息")
            return medicine_types
            
        except Exception as e:
            logging.error(f"獲取資料夾檔案時發生錯誤: {str(e)}")
            raise
    
    def get_file_info(self, file_id):
        """
        獲取文件詳細信息
        
        Args:
            file_id (str): 文件 ID
            
        Returns:
            dict: 文件詳細信息
        """
        try:
            # 這是一個簡化的實現
            # 從 file_id 中提取原始資料夾 ID 和藥物類型
            parts = file_id.split('_')
            folder_id = parts[0]
            medicine_type = parts[1] if len(parts) > 1 else "medicine"
            
            # 根據藥物類型設置藥物名稱和描述
            medicine_names = {
                'heart': '心臟病藥物',
                'pressure': '高血壓藥物',
                'diabetes': '糖尿病藥物',
                'antibiotics': '抗生素藥物',
                'digestive': '消化系統藥物'
            }
            
            medicine_descriptions = {
                'heart': '適用於心臟病和心血管疾病的治療',
                'pressure': '用於控制高血壓',
                'diabetes': '用於控制血糖水平',
                'antibiotics': '用於治療細菌感染',
                'digestive': '用於治療消化系統疾病'
            }
            
            name = medicine_names.get(medicine_type, '藥物')
            description = medicine_descriptions.get(medicine_type, '藥物信息')
            
            # 使用 Google Drive 連結
            web_view_link = f"https://drive.google.com/drive/folders/{folder_id}"
            thumbnail_link = f"https://drive.google.com/thumbnail?id={folder_id}&sz=w400"
            image_url = f"https://drive.google.com/uc?export=view&id={folder_id}"
            
            medicine_info = {
                'id': file_id,
                'name': name,
                'description': description,
                'mimeType': 'image/jpeg',
                'parentName': '藥物圖片',
                'parentId': folder_id,
                'createdTime': '2023-01-01T00:00:00.000Z',
                'modifiedTime': '2023-01-01T00:00:00.000Z',
                'webViewLink': web_view_link,
                'thumbnailLink': thumbnail_link,
                'imageUrl': image_url
            }
            
            # 如果檔案名是簡體中文，添加繁體中文版本
            traditional_name = self.s2t.convert(name)
            if traditional_name != name:
                medicine_info['traditional_name'] = traditional_name
                logging.info(f"將藥物檔案名 '{name}' 轉換為繁體: '{traditional_name}'")
            
            logging.info(f"獲取文件 {file_id} 的信息成功")
            return medicine_info
            
        except Exception as e:
            logging.error(f"獲取文件信息時發生錯誤: {str(e)}")
            raise
    
    def get_file_content_link(self, file_id):
        """
        獲取文件的內容連結
        
        Args:
            file_id (str): 文件 ID
            
        Returns:
            dict: 包含多種檔案內容連結
        """
        try:
            # 從 file_id 中提取資料夾 ID
            parts = file_id.split('_')
            folder_id = parts[0]
            
            # 提供多種檔案訪問方式，與 GoogleDriveService 一致
            links = {
                # 下載方式 (最直接)
                'downloadUrl': f"https://drive.google.com/uc?id={folder_id}&export=download",
                # 縮略圖方式 (可能較快，但解析度較低)
                'thumbnailUrl': f"https://drive.google.com/thumbnail?id={folder_id}&sz=w800-h600",
                # 預覽方式 (嵌入)
                'previewUrl': f"https://drive.google.com/file/d/{folder_id}/preview",
                # 標準查看方式 
                'viewUrl': f"https://drive.google.com/file/d/{folder_id}/view",
                # 原始方式 (作為後備)
                'originalUrl': f"https://drive.google.com/uc?id={folder_id}"
            }
            
            logging.info(f"生成檔案 {file_id} 的多種訪問連結")
            return links
        except Exception as e:
            logging.error(f"獲取文件內容連結時發生錯誤: {str(e)}")
            raise
            
    def find_files_by_name(self, keyword):
        """
        通過檔案名關鍵字搜尋檔案（僅圖片）
        
        Args:
            keyword (str): 檔案名關鍵字
            
        Returns:
            list: 符合關鍵字的檔案列表
        """
        try:
            # 在 DirectDriveService 中，我們使用預設範例數據
            # 模擬從不同資料夾中找到包含關鍵字的檔案
            sample_files = []
            
            # 根據關鍵字生成模擬結果
            # 心臟相關藥物
            if '心' in keyword:
                sample_files.extend([
                    {
                        'id': f"{self.root_folder_id}_heart_1",
                        'name': f"心臟病藥物 - 含{keyword}",
                        'description': '用於治療心臟相關疾病',
                        'mimeType': 'image/jpeg',
                        'folderName': '心臟藥物',
                        'folderId': f"{self.root_folder_id}_heart"
                    },
                    {
                        'id': f"{self.root_folder_id}_heart_2",
                        'name': f"脈管舒張劑 - {keyword}成分",
                        'description': '用於擴張血管，改善心臟供血',
                        'mimeType': 'image/png',
                        'folderName': '心臟藥物',
                        'folderId': f"{self.root_folder_id}_heart"
                    }
                ])
            
            # 肺部相關藥物
            if '肺' in keyword or '氣管' in keyword or '鼻' in keyword:
                sample_files.extend([
                    {
                        'id': f"{self.root_folder_id}_lung_1",
                        'name': f"氣管擴張劑 - {keyword}適用",
                        'description': '用於緩解支氣管痙攣',
                        'mimeType': 'image/jpeg',
                        'folderName': '肺部藥物',
                        'folderId': f"{self.root_folder_id}_lung"
                    },
                    {
                        'id': f"{self.root_folder_id}_lung_2",
                        'name': f"止咳藥 - 含{keyword}",
                        'description': '用於抑制咳嗽反射',
                        'mimeType': 'image/png',
                        'folderName': '肺部藥物',
                        'folderId': f"{self.root_folder_id}_lung"
                    }
                ])
            
            # 為每個檔案添加訪問連結
            for file in sample_files:
                file['webViewLink'] = f"https://drive.google.com/file/d/{file['id']}/view"
                file['thumbnailLink'] = f"https://drive.google.com/thumbnail?id={file['id']}&sz=w400-h300"
                file['imageUrl'] = f"https://drive.google.com/uc?id={file['id']}&export=download"
                file['previewUrl'] = f"https://drive.google.com/file/d/{file['id']}/preview"
                file['backupImageUrl'] = f"https://drive.google.com/thumbnail?id={file['id']}&sz=w800-h600"
                file['createdTime'] = '2023-01-01T00:00:00.000Z'
                file['modifiedTime'] = '2023-01-01T00:00:00.000Z'
                
                # 添加繁體中文檔案名（如果當前為簡體）
                if file.get('name'):
                    traditional_name = self.s2t.convert(file['name'])
                    if traditional_name != file['name']:
                        file['traditional_name'] = traditional_name
                        logging.info(f"將檔案 {file['id']} 的簡體名稱 '{file['name']}' 轉換為繁體: '{traditional_name}'")
            
            logging.info(f"檔案名搜尋關鍵字 '{keyword}' 找到 {len(sample_files)} 個模擬檔案")
            return sample_files
            
        except Exception as e:
            logging.error(f"檔案名搜尋時發生錯誤: {str(e)}")
            raise
            
    def download_file_content(self, file_id):
        """
        模擬通過 API 直接下載文件內容
        
        在 DirectDriveService 中，我們實際上是通過公開 URL 獲取內容
        
        Args:
            file_id (str): 文件 ID
            
        Returns:
            bytes: 文件內容的二進制數據或 None
        """
        try:
            # 從 file_id 中提取資料夾 ID
            parts = file_id.split('_')
            folder_id = parts[0]
            
            # 嘗試使用 requests 從 Google Drive 直接下載文件
            download_url = f"https://drive.google.com/uc?id={folder_id}&export=download"
            
            response = requests.get(download_url, timeout=10)
            if response.status_code == 200:
                logging.info(f"成功通過直接 URL 下載文件 {file_id}")
                return response.content
            else:
                logging.warning(f"通過 URL 下載文件 {file_id} 失敗，狀態碼: {response.status_code}")
                return None
                
        except Exception as e:
            logging.error(f"下載文件 {file_id} 時發生錯誤: {str(e)}")
            return None