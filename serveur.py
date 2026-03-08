import re
import time
import socket
import threading

HOST = '127.0.0.1'  
PORT = 12342  # Port d'écoute du serveur

clients = []
groups = {}
usernames = {}
last_activity = {}
MAX_MEMBERS = 10
PSEUDO_REGEX = re.compile(r'^[a-zA-Z0-9_-]{1,16}$')



def handle_client(conn, addr):
    conn.sendall(b"srv: TCHAT 1\n")  # Envoi version protocole

    pseudo = None

    try:
        while True:
            data = conn.recv(1024)
            if not data:
                break

            message = data.decode().strip()
            print(f"[{addr}] {message}")

            # IIDENTIFICATION 
            if not pseudo and not message.startswith("LOGIN "):
                conn.sendall(b"srv: ERROR 01\n")
                continue

            if message.startswith("LOGIN "):
                requested = message[6:].strip()
                if not PSEUDO_REGEX.match(requested):
                    conn.sendall(b"srv: ERROR 20\n")
                elif requested in usernames.values():
                    conn.sendall(b"srv: ERROR 23\n")
                else:
                    usernames[conn] = requested
                    pseudo = requested
                    conn.sendall(b"srv: OKAY!\n")
                continue

            # CREER GROUPES
            elif message.startswith("CREAT "):
                group_name = message[6:].strip()

                if not PSEUDO_REGEX.match(group_name):  # même regex
                    conn.sendall(b"srv: ERROR 30\n")
                elif group_name in groups:
                    conn.sendall(b"srv: ERROR 33\n")
                else:
                    groups[group_name] = []
                    conn.sendall(b"srv: OKAY!\n")
                continue

            # ENTRER GROUPE
            elif message.startswith("ENTER "):
                group_name = message[6:].strip()

                if group_name not in groups:
                    conn.sendall(b"srv: ERROR 31\n")
                elif conn in groups[group_name]:
                    conn.sendall(b"srv: ERROR 35\n")
                elif len(groups[group_name]) >= MAX_MEMBERS:
                    conn.sendall(b"srv: ERROR 36\n")
                else:
                    groups[group_name].append(conn)
                    conn.sendall(b"srv: OKAY!\n")

                    pseudo_sender = usernames.get(conn, "???")
                    timestamp = str(int(time.time()))
                    notif = f"srv: ENTER {group_name} {pseudo_sender} {timestamp}\n"

                    # AVERTI L'ARRIVER D'un NV MEMBRE
                    for client in groups[group_name]:
                        if client != conn:
                            try:
                                client.sendall(notif.encode())
                            except:
                                pass
                continue

                #SPEAK
            elif message.startswith("SPEAK "):
                group_name = message[6:].strip()

                if group_name not in groups:
                    conn.sendall(b"srv: ERROR 31\n")
                    continue
                if conn not in groups[group_name]:
                    conn.sendall(b"srv: ERROR 34\n")
                    continue

                # Lecture message multi-lignes
                message_lines = []
                while True:
                    conn.sendall(b"*: ")  # invite de saisie
                    line = conn.recv(1024).decode().strip()
                    if line == ".":
                        break
                    message_lines.append(line)

                if not message_lines:
                    conn.sendall(b"srv: ERROR 10\n")
                    continue

                pseudo_sender = usernames.get(conn, "???")
                timestamp = str(int(time.time()))

                print(f"[DEBUG] Diffusion SPEAK de {pseudo_sender} dans {group_name} vers {len(groups[group_name])} clients.")

                header = f"srv: SPEAK {pseudo_sender} {group_name} {timestamp}\n"
                message_text = "\n".join(message_lines) + "\n"

                for client in groups[group_name]:
                    if client != conn:
                        try:
                            client.sendall(header.encode())
                            client.sendall(message_text.encode())
                        except Exception as e:
                            print(f"[!] Erreur en envoyant à {usernames.get(client, '???')}: {e}")

                continue

            #LSMEM
            elif message.startswith("LSMEM "):
                group_name = message[6:].strip()

                if group_name not in groups:
                    conn.sendall(b"srv: ERROR 31\n")
                elif conn not in groups[group_name]:
                    conn.sendall(b"srv: ERROR 34\n")
                else:
                    members = [usernames[c] for c in groups[group_name]]
                    nb = len(members)
                    conn.sendall(f"srv: LSMEM {group_name} {nb}\n".encode())
                    for member in members:
                        conn.sendall(f"srv: {member}\n".encode())
                    continue

            #LEAVE
            elif message.startswith("LEAVE "):
                group_name = message[6:].strip()

                if group_name not in groups:
                    conn.sendall(b"srv: ERROR 31\n")
                elif conn not in groups[group_name]:
                    conn.sendall(b"srv: ERROR 34\n")
                else:
                    groups[group_name].remove(conn)
                    conn.sendall(b"srv: OKAY!\n")

                    pseudo_sender = usernames.get(conn, "???")
                    timestamp = str(int(time.time()))
                    notif = f"srv: LEAVE {group_name} {pseudo_sender} {timestamp}\n"

                    # Avertir les autres membres du groupe que quelqu'un est parti
                    for client in groups[group_name]:
                        try:
                            client.sendall(notif.encode())
                        except:
                            pass
                continue

            #MSSG PV
            elif message.startswith("MSGPV "):
                dest_pseudo = message[6:].strip()

                # Vérifier que le pseudo existe
                dest_conn = None
                for c, p in usernames.items():
                    if p == dest_pseudo:
                        dest_conn = c
                        break
    
                if not dest_conn:
                    conn.sendall(b"srv: ERROR 21\n")
                    continue

                # Lire le message multiligne
                message_lines = []
                while True:
                    line = conn.recv(1024).decode().strip()
                    if line == ".":
                        break
                    message_lines.append(line)

                if not message_lines:
                    conn.sendall(b"srv: ERROR 10\n")
                    continue

                # Envoyer OKAY au client émetteur
                conn.sendall(b"srv: OKAY!\n")

                # Préparer et envoyer le message au destinataire
                pseudo_sender = usernames.get(conn, "???")
                timestamp = str(int(time.time()))

                header = f"srv: MSGPV {pseudo_sender} {timestamp}\n"
                message_text = "\n".join(message_lines) + "\n"

                try:
                    dest_conn.sendall(header.encode())
                    dest_conn.sendall(message_text.encode())
                except:
                    pass

                    continue

            if message == "ALIVE":
                last_activity[conn] = time.time()
                continue

            # Préparer la diffusion
            pseudo_sender = usernames.get(conn, "???")
            timestamp = str(int(time.time()))

            header = f"srv: SPEAK {pseudo_sender} {group_name} {timestamp}\n"
            message_text = "\n".join(message_lines) + "\n"

            for client in groups[group_name]:
                if client != conn:
                    try:
                        client.sendall(header.encode())
                        client.sendall(message_text.encode())
                    except:
                        pass

                continue

            # Autres commandes (à gérer plus tard)
            conn.sendall(b"srv: ERROR 11\n")
    except Exception as e:
        print(f"[-] Erreur avec le client {addr}: {e}")
    finally:
        print(f"[-] Déconnexion de {addr}")
        if conn in usernames:
            del usernames[conn]
        conn.close()




def start_server():
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        s.bind((HOST, PORT))
        s.listen()
        print(f"[+] Serveur en écoute sur {HOST}:{PORT}")
        while True:
            conn, addr = s.accept()
            client_thread = threading.Thread(target=handle_client, args=(conn, addr))
            client_thread.start()
            clients.append(conn)

if __name__ == "__main__":
    start_server()
