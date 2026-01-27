import argparse
from .peer_jail import PeerJail

def main():
    parser = argparse.ArgumentParser(description='启动PeerJail服务')
    parser.add_argument('--host', default='localhost', help='qBittorrent服务地址 (默认: localhost)')
    parser.add_argument('--port', type=int, default=8080, help='qBittorrent服务端口 (默认: 8080)')
    parser.add_argument('--username', default='admin', help='qBittorrent用户名 (默认: admin)')
    parser.add_argument('--password', default='adminadmin', help='qBittorrent密码 (默认: adminadmin)')
    
    args = parser.parse_args()
    
    print(f"启动PeerJail服务，连接到: {args.host}:{args.port}")
    peer_jail = PeerJail(args.host, args.port, args.username, args.password)
    peer_jail.run()

if __name__ == '__main__':
    main()
