import socket
import os
import shutil
import json

BUFFER = 4096

ROOT = os.path.abspath("/sdcard")
cwd = ROOT


def safe_path(path):
    global cwd
    new = os.path.abspath(os.path.join(cwd, path))
    if not new.startswith(ROOT):
        raise Exception("Access denied")
    return new


def recv_line(conn):
    data = b""
    while not data.endswith(b"\n"):
        data += conn.recv(1)
    return data.strip().decode()


def send_text(conn, text):
    conn.sendall((text + "\nEND\n").encode())


def send_file(conn, path):

    size = os.path.getsize(path)

    conn.sendall(b"OK\n")
    conn.sendall(f"{size}\n".encode())

    with open(path, "rb") as f:
        while True:
            data = f.read(BUFFER)
            if not data:
                break
            conn.sendall(data)


def receive_file(conn, path):

    size = int(recv_line(conn))
    received = 0

    with open(path, "wb") as f:
        while received < size:
            data = conn.recv(min(BUFFER, size - received))
            if not data:
                break
            f.write(data)
            received += len(data)


def build_dir_tree(path):

    files = []

    for root, dirs, filenames in os.walk(path):
        for f in filenames:
            full = os.path.join(root, f)
            rel = os.path.relpath(full, path)
            size = os.path.getsize(full)
            files.append((rel, size))

    return files


def send_directory(conn, dirname):

    path = safe_path(dirname)

    if not os.path.isdir(path):
        conn.sendall(b"ERR\n")
        return

    files = build_dir_tree(path)

    conn.sendall(b"OK\n")

    conn.sendall((json.dumps(files) + "\n").encode())

    for rel, size in files:

        full = os.path.join(path, rel)

        with open(full, "rb") as f:
            while True:
                data = f.read(BUFFER)
                if not data:
                    break
                conn.sendall(data)


def receive_directory(conn, dirname):

    path = safe_path(dirname)

    os.makedirs(path, exist_ok=True)

    files = json.loads(recv_line(conn))

    for rel, size in files:

        full = os.path.join(path, rel)

        os.makedirs(os.path.dirname(full), exist_ok=True)

        received = 0

        with open(full, "wb") as f:

            while received < size:

                data = conn.recv(min(BUFFER, size - received))

                if not data:
                    break

                f.write(data)
                received += len(data)


def start_server(port):

    global cwd

    s = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    s.bind(("0.0.0.0", port))
    s.listen(1)

    print("Listening on port", port)

    conn, addr = s.accept()

    print("Connected:", addr)

    while True:

        try:

            cmd = recv_line(conn)
            parts = cmd.split()

            if len(parts) == 0:
                continue

            if parts[0] == "ls":

                files = "\n".join(os.listdir(cwd))
                send_text(conn, files)

            elif parts[0] == "pwd":

                send_text(conn, cwd)

            elif parts[0] == "cd":

                new = safe_path(parts[1])

                if os.path.isdir(new):
                    cwd = new
                    send_text(conn, "OK")
                else:
                    send_text(conn, "Not a directory")

            elif parts[0] == "mkdir":

                os.mkdir(safe_path(parts[1]))
                send_text(conn, "OK")

            elif parts[0] == "rm":

                path = safe_path(parts[1])

                if os.path.isdir(path):
                    shutil.rmtree(path)
                else:
                    os.remove(path)

                send_text(conn, "OK")

            elif parts[0] == "mv":

                shutil.move(safe_path(parts[1]), safe_path(parts[2]))
                send_text(conn, "OK")

            elif parts[0] == "cp":

                shutil.copy2(safe_path(parts[1]), safe_path(parts[2]))
                send_text(conn, "OK")

            elif parts[0] == "get":

                path = safe_path(parts[1])

                if not os.path.exists(path):
                    conn.sendall(b"ERR\n")
                else:
                    send_file(conn, path)

            elif parts[0] == "send":

                conn.sendall(b"READY\n")
                receive_file(conn, safe_path(parts[1]))
                send_text(conn, "OK")

            elif parts[0] == "getdir":

                send_directory(conn, parts[1])

            elif parts[0] == "senddir":

                conn.sendall(b"READY\n")
                receive_directory(conn, parts[1])
                send_text(conn, "OK")

            elif parts[0] == "exit":

                break

            else:

                send_text(conn, "Unknown command")

        except Exception as e:

            send_text(conn, str(e))

    conn.close()


port = int(input("Port: "))
start_server(port)