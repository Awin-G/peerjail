from .models import BanRecord, Peer, PeerStatus
from .qbittorrent_api import QBittorrentAPI
from .logger import logger
from .database import init_db, close_db
import json
from requests.exceptions import RequestException
from datetime import datetime, timedelta
import time


BAN_TIME = {
    -1: None,
    1: timedelta(hours=1),
    2: timedelta(days=1),
    3: timedelta(days=7),
    4: timedelta(days=30),
}

class PeerJail:
    def __init__(self, host, port, username='', password=''):
        self.api = QBittorrentAPI(host, port, username, password)
        self._refresh_torrents()
        init_db()

    def _refresh_torrents(self):
        try:
            self.torrents = self.api.get_torrent_list()
        except RequestException as e:
            logger.error(f"Failed to refresh torrents: {e}")
            self.torrents = None

    def _get_torrent_peers(self, torrent):
        try:
            torrent_hash = torrent.get('hash', '')
            torrent_name = torrent.get('name', '未知种子')
            torrent_size = torrent.get('total_size', 0)  # 获取种子总大小

            if not torrent_hash:
                raise ValueError(f"Torrent hash is empty")
            peers_data = self.api.get_torrent_peers_data(torrent_hash)
            if not peers_data:
                raise ValueError(f"Empty peers data")
            peers_info = peers_data.get('peers', {})
            peers = []
            
            # 添加种子信息到peer数据中
            for peer_id, peer_info in peers_info.items():
                peer_info['torrent_hash'] = torrent_hash
                peer_info['torrent_name'] = torrent_name
                peer_info['peer_id'] = peer_id
                peer_info['torrent_size'] = torrent_size
                
                if torrent_size > 0:
                    ideal_progress = (peer_info.get('uploaded', 0) / torrent_size)
                    peer_info['ideal_progress'] = ideal_progress
                else:
                    peer_info['ideal_progress'] = 0.0
            
                ip = peer_info.get('ip')
                port = peer_info.get('port')
                peer_id = peer_info.get('peer_id', '')
                client = peer_info.get('client', '')
                upload_amount = peer_info.get('uploaded', 0)
                download_amount = peer_info.get('downloaded', 0)
                progress = peer_info.get('progress', 0.0)
                file_relevance = peer_info.get('relevance', 0.0)
                ideal_progress = peer_info.get('ideal_progress', 0.0)

                peer, _ = Peer.get_or_create(
                    ip=ip,
                    port=port,
                    peer_id=peer_id,
                )

                peer.client = client
                peer.last_seen = datetime.now()
                peer.save()

                PeerStatus.create(
                    peer=peer,
                    upload_amount=upload_amount,
                    download_amount=download_amount,
                    progress=progress,
                    file_relevance=file_relevance,
                    ideal_progress=ideal_progress
                )
                peers.append(peer)

            return peers
        except RequestException as e:
            logger.error(f"Failed to get peers for torrent {torrent_hash}: {e}")
            return None

    def _get_all_torrent_peers(self):
        all_peers = []
        if not self.torrents:
            logger.error("No torrents available")
            return all_peers
        
        for torrent in self.torrents:
            peers = self._get_torrent_peers(torrent)
            if peers:
                all_peers.extend(peers)
        
        return all_peers

    def _judge_peer(self, peer) -> str:
        peer_status = PeerStatus.filter(peer=peer).order_by(PeerStatus.seen_at.asc())
        if len(peer_status) == 0:
            return []
        progress = 0.0
        relevance = 0.0
        current_status = peer_status[-1]
        progress = current_status.progress
        relevance = current_status.file_relevance
        ideal_progress = current_status.ideal_progress

        guilty = []

        # 当前情况基础检查
        if ideal_progress > 1.1:
            guilty.append({'severity': 1, 'reason': '理想进度异常'})

        if progress < ideal_progress * 0.8 and ideal_progress > 0.01:
            guilty.append({'severity': 1, 'reason': '进度异常'})

        # if relevance < (ideal_progress - progress):
        #     if relevance == 0.0 and ideal_progress > 0.1:
        #         guilty.append({'severity': 2, 'reason': '文件关联度异常'})
        
        # 进度倒退检查
        for i, j in zip(peer_status[:-1], peer_status[1:]):
            if j.progress < i.progress:
                if j.upload_amount - i.upload_amount > 0:
                    guilty.append({'severity': 2, 'reason': '进度倒退'})

        # 检查屡教不改情况
        ban_history = BanRecord.filter(peer=peer, ban_time__gt=datetime.now() - timedelta(days=30))
        if len(ban_history) >= 3:
            guilty.append({'severity': 3, 'reason': '屡教不改'})

        if any(history.ban_level == 3 for history in ban_history):
            guilty.append({'severity': 4, 'reason': '无可救药'})

        if guilty:
            logger.info(f"peer {peer.ip}:{peer.port}, 进度:{progress}, 关联度:{relevance}, 理想进度:{ideal_progress}, up:{current_status.upload_amount} 被判为 {guilty}")
        return guilty
        
    def _judge_peers(self, peers):
        for peer in peers:
            guilty = self._judge_peer(peer)
            if guilty:
                severity = max([item['severity'] for item in guilty])
                reason = ', '.join([item['reason'] for item in guilty])
                ban_duration = BAN_TIME.get(severity, timedelta(hours=1))
                if ban_duration:
                    unban_time = datetime.now() + ban_duration
                else:
                    unban_time = None
                BanRecord.create(
                    peer=peer,
                    ban_level=severity,
                    ban_reason=reason,
                    ban_duration=ban_duration.total_seconds(),
                    ban_time=datetime.now(),
                    unban_time=unban_time,
                    is_active=True
                )

    def clean_up(self):
        # 删除30天以前的非永久封禁记录
        old_ban_records = BanRecord.filter(ban_time__lt=datetime.now() - timedelta(days=30), ban_level__ne=4)
        for record in old_ban_records:
            record.delete()
        # 删除1天前的peer状态
        old_peer_status = PeerStatus.filter(seen_at__lt=datetime.now() - timedelta(days=1))
        for status in old_peer_status:
            status.delete()
        # 删除没有任何关联的peer
        has_ban_record_ids = BanRecord.select(BanRecord.peer).distinct()
        has_peer_status_ids = PeerStatus.select(PeerStatus.peer).distinct()
        Peer.delete().where(Peer.id.not_in(has_ban_record_ids + has_peer_status_ids)).execute()

    def _run_once(self):
        self._refresh_torrents()
        all_peers = self._get_all_torrent_peers()
        self._judge_peers(all_peers)

        guilty_peers = []

        for peer in all_peers:
            ban_record = BanRecord.get_or_none(peer=peer, is_active=True)
            if ban_record:
                guilty_peers.append(peer)
        
        if guilty_peers:
            ban_prompt = [f"{guilty_peer.ip}:{guilty_peer.port}" for guilty_peer in guilty_peers]
            ban_prompt = '|'.join(ban_prompt)
            logger.info(f"发现 {len(guilty_peers)} 个违规peer，封禁: {ban_prompt}")
            self.api.ban_peers(ban_prompt)

    def run(self):
        while True:
            self._run_once()
            self._release_complete()
            self.clean_up()
            time.sleep(10)

            

    def _release_complete(self):
        complete_ban_records = BanRecord.filter(unban_time__lt=datetime.now(), is_active=True, ban_level__in=['轻度', '中度', '重度'])
        for ban_record in complete_ban_records:
            ban_record.is_active = False
            ban_record.save()
            logger.info(f"成功释放 peer {ban_record.peer.ip}:{ban_record.peer.port}")


if __name__ == '__main__':
    peer_jail = PeerJail('xuebao.com', 8081)
    peer_jail.run()
