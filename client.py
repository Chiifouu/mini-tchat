import socket
import threading

HOST = '127.0.0.1'
PORT = 12342

def receive_messages(sock):
    while True:
        try:
            data = sock.recv(1024)
            if not data:
                break
            print(data.decode().strip())
        except:
            break

def start_client():
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        s.connect((HOST, PORT))
        print(f"[+] Connecté au serveur {HOST}:{PORT}")
        
        threading.Thread(target=receive_messages, args=(s,), daemon=True).start()

        while True:
            msg = input()
            if msg.lower() == "exit":
                break
            s.sendall((msg + "\n").encode())

if __name__ == "__main__":
    start_client()
