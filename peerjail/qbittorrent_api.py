import requests
import json
import logging
import time
from requests.exceptions import RequestException, Timeout, ConnectionError, HTTPError
from .logger import logger

class QBittorrentAPI:
    def __init__(self, host='localhost', port=8080, username=None, password=None, use_https=False, timeout=10, max_retries=3):
        self.host = host
        self.port = port
        self.username = username
        self.password = password
        self.use_https = use_https
        self.base_url = f"{'https' if use_https else 'http'}://{host}:{port}/api/v2"
        self.session = requests.Session()
        self.session.headers.update({'Content-Type': 'application/x-www-form-urlencoded'})
        self.timeout = timeout
        self.max_retries = max_retries
        self.logged_in = False
        
        if username and password:
            self.logged_in = self.login()
    
    def login(self):
        url = f"{self.base_url}/auth/login"
        data = {'username': self.username, 'password': self.password}
        
        for retry in range(self.max_retries):
            try:
                response = self.session.post(url, data=data, timeout=self.timeout)
                response.raise_for_status()
                self.logged_in = True
                logger.info(f"成功登录到 qBittorrent API: {self.host}:{self.port}")
                return True
            except (ConnectionError, Timeout) as e:
                logger.warning(f"登录失败 (尝试 {retry+1}/{self.max_retries}): 连接错误 - {str(e)}")
                if retry < self.max_retries - 1:
                    time.sleep(2 ** retry)  # 指数退避
                    continue
            except HTTPError as e:
                logger.error(f"登录失败: HTTP 错误 - {str(e)}")
            except Exception as e:
                logger.error(f"登录失败: 未知错误 - {str(e)}")
        
        self.logged_in = False
        return False
    
    def _request(self, method, url, **kwargs):
        """
        通用请求方法，处理错误和重试
        """
        # 确保已登录
        if not self.logged_in and self.username and self.password:
            if not self.login():
                raise Exception("无法登录到 qBittorrent API")
        
        for retry in range(self.max_retries):
            try:
                # 添加超时设置
                if 'timeout' not in kwargs:
                    kwargs['timeout'] = self.timeout
                
                response = getattr(self.session, method)(url, **kwargs)
                response.raise_for_status()
                return response
            except (ConnectionError, Timeout) as e:
                logger.warning(f"请求失败 (尝试 {retry+1}/{self.max_retries}): 连接错误 - {str(e)}")
                if retry < self.max_retries - 1:
                    time.sleep(2 ** retry)  # 指数退避
                    continue
            except HTTPError as e:
                # 401 错误表示需要重新登录
                if e.response and e.response.status_code == 401 and self.username and self.password:
                    logger.info("会话过期，尝试重新登录")
                    if self.login() and retry < self.max_retries - 1:
                        time.sleep(1)
                        continue
                logger.error(f"请求失败: HTTP 错误 - {str(e)}")
            except Exception as e:
                logger.error(f"请求失败: 未知错误 - {str(e)}")
        
        raise Exception(f"请求失败，已达到最大重试次数 ({self.max_retries})")
    
    def logout(self):
        url = f"{self.base_url}/auth/logout"
        try:
            response = self._request('get', url)
            self.logged_in = False
            logger.info("成功退出登录")
            return response.status_code == 200
        except Exception as e:
            logger.error(f"退出登录失败: {str(e)}")
            return False
    
    def get_app_version(self):
        url = f"{self.base_url}/app/version"
        try:
            response = self._request('get', url)
            return response.text
        except Exception as e:
            logger.error(f"获取应用版本失败: {str(e)}")
            return None
    
    def get_api_version(self):
        url = f"{self.base_url}/app/webapiVersion"
        try:
            response = self._request('get', url)
            return response.text
        except Exception as e:
            logger.error(f"获取API版本失败: {str(e)}")
            return None
    
    def get_build_info(self):
        url = f"{self.base_url}/app/buildInfo"
        try:
            response = self._request('get', url)
            return response.json()
        except Exception as e:
            logger.error(f"获取构建信息失败: {str(e)}")
            return None
    
    def shutdown_app(self):
        url = f"{self.base_url}/app/shutdown"
        try:
            response = self._request('get', url)
            return response.status_code == 200
        except Exception as e:
            logger.error(f"关闭应用失败: {str(e)}")
            return False
    
    def get_app_preferences(self):
        url = f"{self.base_url}/app/preferences"
        try:
            response = self._request('get', url)
            return response.json()
        except Exception as e:
            logger.error(f"获取应用偏好设置失败: {str(e)}")
            return None
    
    def set_app_preferences(self, preferences):
        url = f"{self.base_url}/app/setPreferences"
        data = {'json': json.dumps(preferences)}
        try:
            response = self._request('post', url, data=data)
            return response.status_code == 200
        except Exception as e:
            logger.error(f"设置应用偏好设置失败: {str(e)}")
            return False
    
    def get_default_save_path(self):
        url = f"{self.base_url}/app/defaultSavePath"
        try:
            response = self._request('get', url)
            return response.text
        except Exception as e:
            logger.error(f"获取默认保存路径失败: {str(e)}")
            return None
    
    def get_global_transfer_info(self):
        url = f"{self.base_url}/transfer/info"
        try:
            response = self._request('get', url)
            return response.json()
        except Exception as e:
            logger.error(f"获取全局传输信息失败: {str(e)}")
            return None
    
    def get_alternative_speed_limits_state(self):
        url = f"{self.base_url}/transfer/speedLimitsMode"
        try:
            response = self._request('get', url)
            return response.text == '1'
        except Exception as e:
            logger.error(f"获取替代速度限制状态失败: {str(e)}")
            return False
    
    def toggle_alternative_speed_limits(self):
        url = f"{self.base_url}/transfer/toggleSpeedLimitsMode"
        try:
            response = self._request('get', url)
            return response.status_code == 200
        except Exception as e:
            logger.error(f"切换替代速度限制失败: {str(e)}")
            return False
    
    def get_global_download_limit(self):
        url = f"{self.base_url}/transfer/downloadLimit"
        try:
            response = self._request('get', url)
            return int(response.text)
        except Exception as e:
            logger.error(f"获取全局下载限制失败: {str(e)}")
            return 0
    
    def set_global_download_limit(self, limit):
        url = f"{self.base_url}/transfer/setDownloadLimit"
        data = {'limit': limit}
        try:
            response = self._request('post', url, data=data)
            return response.status_code == 200
        except Exception as e:
            logger.error(f"设置全局下载限制失败: {str(e)}")
            return False
    
    def get_global_upload_limit(self):
        url = f"{self.base_url}/transfer/uploadLimit"
        try:
            response = self._request('get', url)
            return int(response.text)
        except Exception as e:
            logger.error(f"获取全局上传限制失败: {str(e)}")
            return 0
    
    def set_global_upload_limit(self, limit):
        url = f"{self.base_url}/transfer/setUploadLimit"
        data = {'limit': limit}
        try:
            response = self._request('post', url, data=data)
            return response.status_code == 200
        except Exception as e:
            logger.error(f"设置全局上传限制失败: {str(e)}")
            return False
    
    def ban_peers(self, peers):
        url = f"{self.base_url}/transfer/banPeers"
        data = {'peers': peers}
        try:
            response = self._request('post', url, data=data)
            return response.status_code == 200
        except Exception as e:
            logger.error(f"禁止Peer失败: {str(e)}")
            return False
    
    def get_torrent_list(self, **kwargs):
        url = f"{self.base_url}/torrents/info"
        try:
            response = self._request('get', url, params=kwargs)
            return response.json()
        except Exception as e:
            logger.error(f"获取种子列表失败: {str(e)}")
            return []
    
    def get_torrent_properties(self, torrent_hash):
        url = f"{self.base_url}/torrents/properties"
        params = {'hash': torrent_hash}
        try:
            response = self._request('get', url, params=params)
            return response.json()
        except Exception as e:
            logger.error(f"获取种子属性失败: {str(e)}")
            return None
    
    def get_torrent_trackers(self, torrent_hash):
        url = f"{self.base_url}/torrents/trackers"
        params = {'hash': torrent_hash}
        try:
            response = self._request('get', url, params=params)
            return response.json()
        except Exception as e:
            logger.error(f"获取种子 tracker 失败: {str(e)}")
            return []
    
    def get_torrent_web_seeds(self, torrent_hash):
        url = f"{self.base_url}/torrents/webseeds"
        params = {'hash': torrent_hash}
        try:
            response = self._request('get', url, params=params)
            return response.json()
        except Exception as e:
            logger.error(f"获取种子 webseed 失败: {str(e)}")
            return []
    
    def get_torrent_contents(self, torrent_hash, **kwargs):
        url = f"{self.base_url}/torrents/files"
        params = {'hash': torrent_hash, **kwargs}
        try:
            response = self._request('get', url, params=params)
            return response.json()
        except Exception as e:
            logger.error(f"获取种子内容失败: {str(e)}")
            return []
    
    def get_torrent_pieces_states(self, torrent_hash):
        url = f"{self.base_url}/torrents/pieceStates"
        params = {'hash': torrent_hash}
        try:
            response = self._request('get', url, params=params)
            return response.text
        except Exception as e:
            logger.error(f"获取种子分片状态失败: {str(e)}")
            return ''
    
    def get_torrent_pieces_hashes(self, torrent_hash):
        url = f"{self.base_url}/torrents/pieceHashes"
        params = {'hash': torrent_hash}
        try:
            response = self._request('get', url, params=params)
            return response.text
        except Exception as e:
            logger.error(f"获取种子分片哈希失败: {str(e)}")
            return ''
    
    def pause_torrents(self, hashes):
        url = f"{self.base_url}/torrents/pause"
        data = {'hashes': hashes}
        try:
            response = self._request('post', url, data=data)
            return response.status_code == 200
        except Exception as e:
            logger.error(f"暂停种子失败: {str(e)}")
            return False
    
    def resume_torrents(self, hashes):
        url = f"{self.base_url}/torrents/resume"
        data = {'hashes': hashes}
        try:
            response = self._request('post', url, data=data)
            return response.status_code == 200
        except Exception as e:
            logger.error(f"恢复种子失败: {str(e)}")
            return False
    
    def delete_torrents(self, hashes, delete_files=False):
        url = f"{self.base_url}/torrents/delete"
        data = {'hashes': hashes, 'deleteFiles': 'true' if delete_files else 'false'}
        try:
            response = self._request('post', url, data=data)
            return response.status_code == 200
        except Exception as e:
            logger.error(f"删除种子失败: {str(e)}")
            return False
    
    def recheck_torrents(self, hashes):
        url = f"{self.base_url}/torrents/recheck"
        data = {'hashes': hashes}
        try:
            response = self._request('post', url, data=data)
            return response.status_code == 200
        except Exception as e:
            logger.error(f"重新检查种子失败: {str(e)}")
            return False
    
    def reannounce_torrents(self, hashes):
        url = f"{self.base_url}/torrents/reannounce"
        data = {'hashes': hashes}
        try:
            response = self._request('post', url, data=data)
            return response.status_code == 200
        except Exception as e:
            logger.error(f"重新公告种子失败: {str(e)}")
            return False
    
    def edit_tracker(self, torrent_hash, original_url, new_url):
        url = f"{self.base_url}/torrents/editTracker"
        data = {'hash': torrent_hash, 'origUrl': original_url, 'newUrl': new_url}
        try:
            response = self._request('post', url, data=data)
            return response.status_code == 200
        except Exception as e:
            logger.error(f"编辑 tracker 失败: {str(e)}")
            return False
    
    def remove_tracker(self, torrent_hash, urls):
        url = f"{self.base_url}/torrents/removeTracker"
        data = {'hash': torrent_hash, 'urls': urls}
        try:
            response = self._request('post', url, data=data)
            return response.status_code == 200
        except Exception as e:
            logger.error(f"删除 tracker 失败: {str(e)}")
            return False
    
    def add_peers(self, torrent_hash, peers):
        url = f"{self.base_url}/torrents/addPeers"
        data = {'hash': torrent_hash, 'peers': peers}
        try:
            response = self._request('post', url, data=data)
            return response.status_code == 200
        except Exception as e:
            logger.error(f"添加 peers 失败: {str(e)}")
            return False
    
    def add_torrent(self, **kwargs):
        url = f"{self.base_url}/torrents/add"
        try:
            response = self._request('post', url, data=kwargs)
            return response.status_code == 200
        except Exception as e:
            logger.error(f"添加种子失败: {str(e)}")
            return False
    
    def add_trackers(self, torrent_hash, urls):
        url = f"{self.base_url}/torrents/addTrackers"
        data = {'hash': torrent_hash, 'urls': urls}
        try:
            response = self._request('post', url, data=data)
            return response.status_code == 200
        except Exception as e:
            logger.error(f"添加 tracker 失败: {str(e)}")
            return False
    
    def increase_priority(self, hashes):
        url = f"{self.base_url}/torrents/increasePrio"
        data = {'hashes': hashes}
        try:
            response = self._request('post', url, data=data)
            return response.status_code == 200
        except Exception as e:
            logger.error(f"增加优先级失败: {str(e)}")
            return False
    
    def decrease_priority(self, hashes):
        url = f"{self.base_url}/torrents/decreasePrio"
        data = {'hashes': hashes}
        try:
            response = self._request('post', url, data=data)
            return response.status_code == 200
        except Exception as e:
            logger.error(f"降低优先级失败: {str(e)}")
            return False
    
    def maximal_priority(self, hashes):
        url = f"{self.base_url}/torrents/topPrio"
        data = {'hashes': hashes}
        try:
            response = self._request('post', url, data=data)
            return response.status_code == 200
        except Exception as e:
            logger.error(f"设置最高优先级失败: {str(e)}")
            return False
    
    def minimal_priority(self, hashes):
        url = f"{self.base_url}/torrents/bottomPrio"
        data = {'hashes': hashes}
        try:
            response = self._request('post', url, data=data)
            return response.status_code == 200
        except Exception as e:
            logger.error(f"设置最低优先级失败: {str(e)}")
            return False
    
    def set_file_priority(self, torrent_hash, file_ids, priority):
        url = f"{self.base_url}/torrents/filePrio"
        data = {'hash': torrent_hash, 'id': file_ids, 'priority': priority}
        try:
            response = self._request('post', url, data=data)
            return response.status_code == 200
        except Exception as e:
            logger.error(f"设置文件优先级失败: {str(e)}")
            return False
    
    def get_torrent_download_limit(self, torrent_hash):
        url = f"{self.base_url}/torrents/downloadLimit"
        params = {'hash': torrent_hash}
        try:
            response = self._request('get', url, params=params)
            return int(response.text)
        except Exception as e:
            logger.error(f"获取种子下载限制失败: {str(e)}")
            return 0
    
    def set_torrent_download_limit(self, torrent_hash, limit):
        url = f"{self.base_url}/torrents/setDownloadLimit"
        data = {'hash': torrent_hash, 'limit': limit}
        try:
            response = self._request('post', url, data=data)
            return response.status_code == 200
        except Exception as e:
            logger.error(f"设置种子下载限制失败: {str(e)}")
            return False
    
    def set_torrent_share_limit(self, torrent_hash, ratio_limit, seeding_time_limit):
        url = f"{self.base_url}/torrents/setShareLimits"
        data = {'hash': torrent_hash, 'ratioLimit': ratio_limit, 'seedingTimeLimit': seeding_time_limit}
        try:
            response = self._request('post', url, data=data)
            return response.status_code == 200
        except Exception as e:
            logger.error(f"设置种子分享限制失败: {str(e)}")
            return False
    
    def get_torrent_upload_limit(self, torrent_hash):
        url = f"{self.base_url}/torrents/uploadLimit"
        params = {'hash': torrent_hash}
        try:
            response = self._request('get', url, params=params)
            return int(response.text)
        except Exception as e:
            logger.error(f"获取种子上传限制失败: {str(e)}")
            return 0
    
    def set_torrent_upload_limit(self, torrent_hash, limit):
        url = f"{self.base_url}/torrents/setUploadLimit"
        data = {'hash': torrent_hash, 'limit': limit}
        try:
            response = self._request('post', url, data=data)
            return response.status_code == 200
        except Exception as e:
            logger.error(f"设置种子上传限制失败: {str(e)}")
            return False
    
    def set_torrent_location(self, hashes, location):
        url = f"{self.base_url}/torrents/setLocation"
        data = {'hashes': hashes, 'location': location}
        try:
            response = self._request('post', url, data=data)
            return response.status_code == 200
        except Exception as e:
            logger.error(f"设置种子位置失败: {str(e)}")
            return False
    
    def set_torrent_name(self, torrent_hash, name):
        url = f"{self.base_url}/torrents/rename"
        data = {'hash': torrent_hash, 'name': name}
        try:
            response = self._request('post', url, data=data)
            return response.status_code == 200
        except Exception as e:
            logger.error(f"重命名种子失败: {str(e)}")
            return False
    
    def set_torrent_category(self, hashes, category):
        url = f"{self.base_url}/torrents/setCategory"
        data = {'hashes': hashes, 'category': category}
        try:
            response = self._request('post', url, data=data)
            return response.status_code == 200
        except Exception as e:
            logger.error(f"设置种子分类失败: {str(e)}")
            return False
    
    def get_all_categories(self):
        url = f"{self.base_url}/torrents/categories"
        try:
            response = self._request('get', url)
            return response.json()
        except Exception as e:
            logger.error(f"获取所有分类失败: {str(e)}")
            return {}
    
    def add_category(self, category, save_path=None):
        url = f"{self.base_url}/torrents/createCategory"
        data = {'category': category}
        if save_path:
            data['savePath'] = save_path
        try:
            response = self._request('post', url, data=data)
            return response.status_code == 200
        except Exception as e:
            logger.error(f"添加分类失败: {str(e)}")
            return False
    
    def edit_category(self, category, save_path):
        url = f"{self.base_url}/torrents/editCategory"
        data = {'category': category, 'savePath': save_path}
        try:
            response = self._request('post', url, data=data)
            return response.status_code == 200
        except Exception as e:
            logger.error(f"编辑分类失败: {str(e)}")
            return False
    
    def remove_categories(self, categories):
        url = f"{self.base_url}/torrents/removeCategories"
        data = {'categories': categories}
        try:
            response = self._request('post', url, data=data)
            return response.status_code == 200
        except Exception as e:
            logger.error(f"删除分类失败: {str(e)}")
            return False
    
    def add_torrent_tags(self, hashes, tags):
        url = f"{self.base_url}/torrents/addTags"
        data = {'hashes': hashes, 'tags': tags}
        try:
            response = self._request('post', url, data=data)
            return response.status_code == 200
        except Exception as e:
            logger.error(f"添加种子标签失败: {str(e)}")
            return False
    
    def remove_torrent_tags(self, hashes, tags):
        url = f"{self.base_url}/torrents/removeTags"
        data = {'hashes': hashes, 'tags': tags}
        try:
            response = self._request('post', url, data=data)
            return response.status_code == 200
        except Exception as e:
            logger.error(f"删除种子标签失败: {str(e)}")
            return False
    
    def get_all_tags(self):
        url = f"{self.base_url}/torrents/tags"
        try:
            response = self._request('get', url)
            return response.json()
        except Exception as e:
            logger.error(f"获取所有标签失败: {str(e)}")
            return []
    
    def create_tags(self, tags):
        url = f"{self.base_url}/torrents/createTags"
        data = {'tags': tags}
        try:
            response = self._request('post', url, data=data)
            return response.status_code == 200
        except Exception as e:
            logger.error(f"创建标签失败: {str(e)}")
            return False
    
    def delete_tags(self, tags):
        url = f"{self.base_url}/torrents/deleteTags"
        data = {'tags': tags}
        try:
            response = self._request('post', url, data=data)
            return response.status_code == 200
        except Exception as e:
            logger.error(f"删除标签失败: {str(e)}")
            return False
    
    def set_automatic_torrent_management(self, hashes, enabled):
        url = f"{self.base_url}/torrents/setAutoTMM"
        data = {'hashes': hashes, 'enable': 'true' if enabled else 'false'}
        try:
            response = self._request('post', url, data=data)
            return response.status_code == 200
        except Exception as e:
            logger.error(f"设置自动种子管理失败: {str(e)}")
            return False
    
    def toggle_sequential_download(self, hashes):
        url = f"{self.base_url}/torrents/toggleSequentialDownload"
        data = {'hashes': hashes}
        try:
            response = self._request('post', url, data=data)
            return response.status_code == 200
        except Exception as e:
            logger.error(f"切换顺序下载失败: {str(e)}")
            return False
    
    def set_first_last_piece_priority(self, hashes, enabled):
        url = f"{self.base_url}/torrents/toggleFirstLastPiecePrio"
        data = {'hashes': hashes, 'enable': 'true' if enabled else 'false'}
        try:
            response = self._request('post', url, data=data)
            return response.status_code == 200
        except Exception as e:
            logger.error(f"设置首尾分片优先级失败: {str(e)}")
            return False
    
    def set_force_start(self, hashes, enabled):
        url = f"{self.base_url}/torrents/setForceStart"
        data = {'hashes': hashes, 'value': 'true' if enabled else 'false'}
        try:
            response = self._request('post', url, data=data)
            return response.status_code == 200
        except Exception as e:
            logger.error(f"设置强制开始失败: {str(e)}")
            return False
    
    def set_super_seeding(self, hashes, enabled):
        url = f"{self.base_url}/torrents/setSuperSeeding"
        data = {'hashes': hashes, 'value': 'true' if enabled else 'false'}
        try:
            response = self._request('post', url, data=data)
            return response.status_code == 200
        except Exception as e:
            logger.error(f"设置超级种子失败: {str(e)}")
            return False
    
    def rename_file(self, torrent_hash, old_path, new_name):
        url = f"{self.base_url}/torrents/renameFile"
        data = {'hash': torrent_hash, 'oldPath': old_path, 'newName': new_name}
        try:
            response = self._request('post', url, data=data)
            return response.status_code == 200
        except Exception as e:
            logger.error(f"重命名文件失败: {str(e)}")
            return False
    
    def rename_folder(self, torrent_hash, old_path, new_name):
        url = f"{self.base_url}/torrents/renameFolder"
        data = {'hash': torrent_hash, 'oldPath': old_path, 'newName': new_name}
        try:
            response = self._request('post', url, data=data)
            return response.status_code == 200
        except Exception as e:
            logger.error(f"重命名文件夹失败: {str(e)}")
            return False
    
    def get_main_data(self, rid=0):
        url = f"{self.base_url}/sync/maindata"
        params = {'rid': rid}
        try:
            response = self._request('get', url, params=params)
            return response.json()
        except Exception as e:
            logger.error(f"获取主数据失败: {str(e)}")
            return {}
    
    def get_torrent_peers_data(self, torrent_hash, rid=0):
        url = f"{self.base_url}/sync/torrentPeers"
        params = {'hash': torrent_hash, 'rid': rid}
        try:
            response = self._request('get', url, params=params)
            return response.json()
        except Exception as e:
            logger.error(f"获取种子 peers 数据失败: {str(e)}")
            return {}
    
    def get_log(self, **kwargs):
        url = f"{self.base_url}/log/main"
        try:
            response = self._request('get', url, params=kwargs)
            return response.json()
        except Exception as e:
            logger.error(f"获取日志失败: {str(e)}")
            return []
    
    def get_peer_log(self, **kwargs):
        url = f"{self.base_url}/log/peers"
        try:
            response = self._request('get', url, params=kwargs)
            return response.json()
        except Exception as e:
            logger.error(f"获取 peer 日志失败: {str(e)}")
            return []
