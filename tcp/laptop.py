import socket
import os
import json

BUFFER = 4096


def recv_line(sock):
    data = b""
    while not data.endswith(b"\n"):
        data += sock.recv(1)
    return data.strip().decode()


def receive_until(sock):

    data = b""

    while b"\nEND\n" not in data:
        data += sock.recv(BUFFER)

    return data.replace(b"\nEND\n", b"").decode()


def send_file(sock, filename):

    size = os.path.getsize(filename)

    sock.sendall(f"{size}\n".encode())

    with open(filename, "rb") as f:
        while True:
            data = f.read(BUFFER)
            if not data:
                break
            sock.sendall(data)


def receive_file(sock, filename):

    status = recv_line(sock)

    if status != "OK":
        print("File not found")
        return

    size = int(recv_line(sock))

    received = 0

    with open(filename, "wb") as f:

        while received < size:

            data = sock.recv(min(BUFFER, size - received))

            if not data:
                break

            f.write(data)
            received += len(data)

    print("Download complete")


def build_dir_tree(path):

    files = []

    for root, dirs, filenames in os.walk(path):
        for f in filenames:
            full = os.path.join(root, f)
            rel = os.path.relpath(full, path)
            size = os.path.getsize(full)
            files.append((rel, size))

    return files


def send_directory(sock, path):

    files = build_dir_tree(path)

    sock.sendall((json.dumps(files) + "\n").encode())

    for rel, size in files:

        full = os.path.join(path, rel)

        with open(full, "rb") as f:
            while True:
                data = f.read(BUFFER)
                if not data:
                    break
                sock.sendall(data)

    print("Folder upload complete")


def receive_directory(sock, dirname):

    status = recv_line(sock)

    if status != "OK":
        print("Folder not found")
        return

    files = json.loads(recv_line(sock))

    os.makedirs(dirname, exist_ok=True)

    for rel, size in files:

        full = os.path.join(dirname, rel)

        os.makedirs(os.path.dirname(full), exist_ok=True)

        received = 0

        with open(full, "wb") as f:

            while received < size:

                data = sock.recv(min(BUFFER, size - received))

                f.write(data)
                received += len(data)

    print("Folder download complete")


def connect(ip, port):

    s = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    s.connect((ip, port))

    print("Connected")

    while True:

        cmd = input("wifi-shell > ")

        if cmd.startswith("send"):

            s.sendall((cmd + "\n").encode())
            recv_line(s)

            filename = cmd.split()[1]

            send_file(s, filename)

            print(receive_until(s))

        elif cmd.startswith("get") and not cmd.startswith("getdir"):

            s.sendall((cmd + "\n").encode())

            filename = cmd.split()[1]

            receive_file(s, filename)

        elif cmd.startswith("senddir"):

            s.sendall((cmd + "\n").encode())

            recv_line(s)

            folder = cmd.split()[1]

            send_directory(s, folder)

            print(receive_until(s))

        elif cmd.startswith("getdir"):

            s.sendall((cmd + "\n").encode())

            folder = cmd.split()[1]

            receive_directory(s, folder)

        elif cmd == "exit":

            s.sendall((cmd + "\n").encode())
            break

        else:

            s.sendall((cmd + "\n").encode())

            print(receive_until(s))

    s.close()


ip = input("Phone IP: ")
port = int(input("Port: "))

connect(ip, port)