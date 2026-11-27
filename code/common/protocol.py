"""
protocol.py - Protocole de communication JSON sur TCP
Chaque message est une ligne JSON terminee par un saut de ligne.
C'est le "framing" necessaire car TCP est un flux d'octets sans frontiere.
"""
import json
import socket


def envoyer_message(sock, message_dict):
    """
    Envoyer un message (dictionnaire) sur une socket TCP.
    On convertit en JSON + saut de ligne, puis on encode en bytes.
    """
    ligne = json.dumps(message_dict) + "\n"
    sock.sendall(ligne.encode("utf-8"))


def recevoir_message(sock):
    """
    Recevoir un message JSON depuis une socket TCP.
    On lit octet par octet jusqu'au saut de ligne.
    Retourne un dictionnaire ou None si la connexion est fermee.
    """
    buffer = b""
    while True:
        try:
            octet = sock.recv(1)
            if not octet:
                # Connexion fermee
                return None
            if octet == b"\n":
                break
            buffer += octet
        except (ConnectionResetError, OSError):
            return None

    if not buffer:
        return None

    try:
        message = json.loads(buffer.decode("utf-8"))
        return message
    except json.JSONDecodeError:
        return None


def creer_socket_client(host, port):
    """Creer une socket TCP client et se connecter au serveur."""
    sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    sock.connect((host, port))
    return sock


def creer_socket_serveur(host, port):
    """Creer une socket TCP serveur, bind et listen."""
    sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    sock.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
    sock.bind((host, port))
    sock.listen(5)
    return sock

