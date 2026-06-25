import socket
import sys
import time
import json
import logging
import argparse
from typing import Dict, Any

try:
    import netifaces as netfe
    import psutil
    from rich.live import Live
    from rich.table import Table
    from rich.console import Console
    from fastapi import FastAPI
    from fastapi.responses import HTMLResponse
    import uvicorn
except ImportError as e:
    print(f"Missing dependency: {e.name}")
    print("install python -m pip install netifaces psutil rich fastapi uvicorn")
    sys.exit(1)




logging.basicConfig(
    filename='network_master.log',
    level=logging.INFO,
    format='%(asctime)s [%(levelname)s] %(message)s'
)




def check_internet(host="8.8.8.8", port=53, timeout=3) -> bool:
    """Cek koneksi internet dengan mencoba menghubungi DNS Google."""
    try:
        socket.setdefaulttimeout(timeout)
        socket.socket(socket.AF_INET, socket.SOCK_STREAM).connect((host, port))
        return True
    except socket.error:
        return False

def get_network_data() -> Dict[str, Any]:
    """Mengambil semua data IP, MAC, dan status Internet."""
    is_online = check_internet()
    data = {
        "hostname": socket.gethostname(),
        "internet_status": "🟢 ONLINE" if is_online else "🔴 OFFLINE",
        "interfaces": {}
    }
    
    for iface in netfe.interfaces():
        iface_data = {'ipv4': '-', 'ipv6': '-', 'mac': '-'}
        try:
            addrs = netfe.ifaddresses(iface)
            if netfe.AF_INET in addrs:
                iface_data['ipv4'] = addrs[netfe.AF_INET][0]['addr']
            if netfe.AF_INET6 in addrs:
                iface_data['ipv6'] = addrs[netfe.AF_INET6][0]['addr'].split('%')[0]
            if netfe.AF_LINK in addrs:
                iface_data['mac'] = addrs[netfe.AF_LINK][0]['addr']
        except Exception:
            pass
        data["interfaces"][iface] = iface_data
        
    return data




app = FastAPI(title="Network Master API")

HTML_TEMPLATE = """
<!DOCTYPE html>
<html lang="id">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>Ultimate Network Dashboard</title>
    <script src="https://cdn.tailwindcss.com"></script>
</head>
<body class="bg-gray-900 text-gray-100 font-sans p-8">
    <div class="max-w-5xl mx-auto">
        <div class="flex justify-between items-center bg-gray-800 p-6 rounded-lg shadow-lg mb-8 border border-gray-700">
            <div>
                <h1 class="text-3xl font-bold text-blue-400">🌐 Network Dashboard</h1>
                <p class="text-gray-400 mt-1">Real-time Host & Interface Monitor</p>
            </div>
            <div class="text-right">
                <p class="text-sm text-gray-400">Hostname</p>
                <p id="hostname" class="text-xl font-semibold text-white">Loading...</p>
                <div class="mt-2">
                    <span id="internet-status" class="px-3 py-1 text-sm font-bold rounded-full bg-gray-700 text-gray-300">
                        Menunggu status...
                    </span>
                </div>
            </div>
        </div>
        <div class="bg-gray-800 rounded-lg shadow-lg overflow-hidden border border-gray-700">
            <table class="w-full text-left border-collapse">
                <thead>
                    <tr class="bg-gray-700 text-gray-300">
                        <th class="p-4 border-b border-gray-600">Interface</th>
                        <th class="p-4 border-b border-gray-600">MAC Address</th>
                        <th class="p-4 border-b border-gray-600">IPv4</th>
                        <th class="p-4 border-b border-gray-600">IPv6</th>
                    </tr>
                </thead>
                <tbody id="interface-table">
                    <tr><td colspan="4" class="p-4 text-center text-gray-400">Memuat data antarmuka...</td></tr>
                </tbody>
            </table>
        </div>
    </div>
    <script>
        async function fetchNetworkData() {
            try {
                const response = await fetch('/api/status');
                const data = await response.json();
                document.getElementById('hostname').innerText = data.hostname;
                
                const statusBadge = document.getElementById('internet-status');
                statusBadge.innerText = data.internet_status;
                if (data.internet_status.includes('ONLINE')) {
                    statusBadge.className = "px-3 py-1 text-sm font-bold rounded-full bg-green-900 text-green-300 border border-green-500";
                } else {
                    statusBadge.className = "px-3 py-1 text-sm font-bold rounded-full bg-red-900 text-red-300 border border-red-500";
                }

                const tbody = document.getElementById('interface-table');
                tbody.innerHTML = ''; 
                for (const [iface, info] of Object.entries(data.interfaces)) {
                    const row = `<tr class="hover:bg-gray-750 transition-colors">
                        <td class="p-4 border-b border-gray-700 font-mono text-blue-300">${iface}</td>
                        <td class="p-4 border-b border-gray-700 font-mono text-sm">${info.mac}</td>
                        <td class="p-4 border-b border-gray-700 font-mono text-sm text-green-400">${info.ipv4}</td>
                        <td class="p-4 border-b border-gray-700 font-mono text-xs text-gray-400 truncate max-w-xs">${info.ipv6}</td>
                    </tr>`;
                    tbody.innerHTML += row;
                }
            } catch (error) {
                console.error("Gagal mengambil data:", error);
            }
        }
        fetchNetworkData();
        setInterval(fetchNetworkData, 2000);
    </script>
</body>
</html>
"""

@app.get("/")
def read_root():
    return {"message": "API berjalan. Buka /dashboard untuk melihat UI, atau /api/status untuk raw JSON."}

@app.get("/api/status")
def get_status():
    data = get_network_data()
    logging.info(f"API diakses. Internet Status: {data['internet_status']}")
    return data

@app.get("/dashboard", response_class=HTMLResponse)
def show_dashboard():
    return HTML_TEMPLATE

def run_api(host="0.0.0.0", port=8000):
    print(f"Web Dashboard aktif!")
    print(f"Buka browser Anda dan kunjungi: http://localhost:{port}/dashboard")
    print("Tekan Ctrl+C di terminal ini untuk mematikan server.")
    uvicorn.run(app, host=host, port=port, log_level="warning")




def format_speed(bytes_per_sec: float) -> str:
    """Mengubah format byte menjadi KB/s atau MB/s."""
    if bytes_per_sec < 1024:
        return f"{bytes_per_sec:.1f} B/s"
    elif bytes_per_sec < 1024 * 1024:
        return f"{bytes_per_sec / 1024:.1f} KB/s"
    else:
        return f"{bytes_per_sec / (1024 * 1024):.1f} MB/s"

def generate_live_table(net_data, io_speeds) -> Table:
    """Membuat tabel ASCII dinamis untuk Rich Live."""
    table = Table(title=f"📡 REAL-TIME NETWORK MONITOR | Host: {net_data['hostname']} | Internet: {net_data['internet_status']}")
    
    table.add_column("Interface", style="cyan", no_wrap=True)
    table.add_column("IPv4", style="magenta")
    table.add_column("Upload (TX)", style="green", justify="right")
    table.add_column("Download (RX)", style="yellow", justify="right")

    for iface, info in net_data['interfaces'].items():
        if info['ipv4'] == '-' or info['ipv4'] == '127.0.0.1':
            continue
            
        speed = io_speeds.get(iface, {'tx': 0, 'rx': 0})
        tx_str = format_speed(speed['tx'])
        rx_str = format_speed(speed['rx'])
        
        table.add_row(iface, info['ipv4'], tx_str, rx_str)
        
    return table

def run_monitor():
    console = Console()
    console.clear()
    
    old_io = psutil.net_io_counters(pernic=True)
    
    try:
        with Live(console=console, refresh_per_second=2) as live:
            while True:
                time.sleep(1)
                new_io = psutil.net_io_counters(pernic=True)
                io_speeds = {}
                
                for iface, stats in new_io.items():
                    if iface in old_io:
                        tx_speed = stats.bytes_sent - old_io[iface].bytes_sent
                        rx_speed = stats.bytes_recv - old_io[iface].bytes_recv
                        io_speeds[iface] = {'tx': tx_speed, 'rx': rx_speed}
                
                old_io = new_io
                net_data = get_network_data()
                
                live.update(generate_live_table(net_data, io_speeds))
                
                if net_data['internet_status'] == "🔴 OFFLINE":
                    logging.warning("Peringatan: Koneksi Internet Terputus!")
                    
    except KeyboardInterrupt:
        console.print("\n[bold red]Monitoring dihentikan.[/bold red]")
        sys.exit(0)


def main():
    parser = argparse.ArgumentParser(description="Ultimate Network Master CLI")
    parser.add_argument('--monitor', action='store_true', help="Jalankan Real-Time Traffic Monitor di Terminal")
    parser.add_argument('--api', action='store_true', help="Jalankan Web Dashboard API (FastAPI)")
    parser.add_argument('--check', action='store_true', help="Cek status sekali jalan dan catat ke log")
    
    args = parser.parse_args()
    logging.info("Aplikasi dijalankan.")

    if args.monitor:
        run_monitor()
    elif args.api:
        run_api()
    elif args.check or len(sys.argv) == 1:
        print("Mengecek Jaringan...")
        data = get_network_data()
        print(json.dumps(data, indent=4))
        logging.info("Pengecekan jaringan selesai (One-shot mode).")
        print("\nTips Coba jalankan dengan argumen --monitor atau --api")

if __name__ == '__main__':
    main()