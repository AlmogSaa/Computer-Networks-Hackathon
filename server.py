import socket
import threading
import time
import random
import protocol

# Configuration
SERVER_NAME = "Nadav's Casino"
SERVER_IP = "0.0.0.0"  # Listen on all network interfaces
BROADCAST_IP = "255.255.255.255"


class BlackjackServer:
    def __init__(self):
        # Setup TCP Socket (Game connection)
        self.tcp_sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        self.tcp_sock.bind((SERVER_IP, 0))  # Bind to ephemeral port
        self.server_port = self.tcp_sock.getsockname()[1]
        self.tcp_sock.listen(5)

        # Setup UDP Socket (Broadcast offers)
        self.udp_sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM, socket.IPPROTO_UDP)
        self.udp_sock.setsockopt(socket.SOL_SOCKET, socket.SO_BROADCAST, 1)

        print(f"=== Server Started ===")
        print(f"IP: {socket.gethostbyname(socket.gethostname())}")
        print(f"Listening on TCP Port: {self.server_port}")

    def start(self):
        """Starts the broadcast thread and listens for TCP connections."""
        # Run UDP broadcast in background
        threading.Thread(target=self.broadcast_offers, daemon=True).start()

        try:
            while True:
                # Accept new client
                client_sock, addr = self.tcp_sock.accept()
                print(f"[+] Connection accepted from: {addr}")
                # Handle client in a separate thread
                threading.Thread(target=self.handle_client, args=(client_sock,)).start()
        except Exception as e:
            print(f"Server Error: {e}")

    def broadcast_offers(self):
        """Broadcasts UDP offers every 1 second."""
        packet = protocol.pack_offer(self.server_port, SERVER_NAME)
        while True:
            try:
                self.udp_sock.sendto(packet, (BROADCAST_IP, protocol.UDP_PORT))
                time.sleep(1)
            except:
                pass

    def handle_client(self, conn):
        """Main game loop for a specific client."""
        client_addr = conn.getpeername()
        try:
            conn.settimeout(60)  # 60 seconds timeout for inactivity

            # 1. Receive initial request
            data = conn.recv(1024)
            req = protocol.unpack_request(data)

            if not req:
                print(f"[-] Invalid request from {client_addr}")
                return

            num_rounds, team_name = req
            print(f"[!] Team '{team_name}' started {num_rounds} rounds.")

            # 2. Play the requested number of rounds
            for i in range(num_rounds):
                self.play_round(conn)

            print(f"[V] Finished serving {team_name}.")

        except socket.timeout:
            print(f"[-] Timeout: {client_addr} was too slow.")
        except Exception as e:
            print(f"[-] Error with {client_addr}: {e}")
        finally:
            conn.close()  # Ensure connection is closed

    def play_round(self, conn):
        """Logic for a single round of Blackjack."""
        # Initialize deck (1-13) and shuffle
        deck = [(rank, suit) for rank in range(1, 14) for suit in range(4)]
        random.shuffle(deck)

        # Deal initial cards
        player_cards = [deck.pop(), deck.pop()]
        dealer_cards = [deck.pop(), deck.pop()]

        # Send Player's cards
        self.send_card(conn, protocol.RESULT_ACTIVE, player_cards[0])
        time.sleep(0.05)  # Prevent packet merging
        self.send_card(conn, protocol.RESULT_ACTIVE, player_cards[1])
        time.sleep(0.05)

        # Send Dealer's FIRST card (Visible)
        self.send_card(conn, protocol.RESULT_ACTIVE, dealer_cards[0])

        player_sum = self.calc_score(player_cards)

        # --- Player Turn ---
        while player_sum < 21:
            try:
                # Wait for player decision ('Hittt' or 'Stand')
                decision = protocol.unpack_payload_client(conn.recv(1024))

                if decision == "Hittt":
                    new_card = deck.pop()
                    player_cards.append(new_card)
                    player_sum = self.calc_score(player_cards)

                    if player_sum > 21:
                        # Player Busted (Loss)
                        self.send_card(conn, protocol.RESULT_LOSS, new_card)
                        return
                    else:
                        # Continue playing
                        self.send_card(conn, protocol.RESULT_ACTIVE, new_card)

                else:  # Stand
                    break
            except:
                return

        # --- Dealer Turn ---
        # Reveal hidden card
        self.send_card(conn, protocol.RESULT_ACTIVE, dealer_cards[1])
        time.sleep(0.5)

        dealer_sum = self.calc_score(dealer_cards)

        # Dealer hits until 17
        while dealer_sum < 17:
            new_card = deck.pop()
            dealer_cards.append(new_card)
            dealer_sum = self.calc_score(dealer_cards)
            self.send_card(conn, protocol.RESULT_ACTIVE, new_card)
            time.sleep(0.5)

        # --- Determine Winner ---
        if player_sum > 21:
            res = protocol.RESULT_LOSS
        elif dealer_sum > 21:
            res = protocol.RESULT_WIN
        elif player_sum > dealer_sum:
            res = protocol.RESULT_WIN
        elif dealer_sum > player_sum:
            res = protocol.RESULT_LOSS
        else:
            res = protocol.RESULT_TIE

        # Send Final Result
        self.send_card(conn, res, (0, 0))

    def send_card(self, conn, result, card):
        conn.sendall(protocol.pack_payload_server(result, card[0], card[1]))

    def calc_score(self, cards):
        total = 0
        aces = 0
        for rank, _ in cards:
            if rank == 1:  # Ace
                aces += 1
                total += 11
            elif rank >= 10:  # Face cards
                total += 10
            else:
                total += rank
        # Adjust Aces if over 21
        while total > 21 and aces > 0:
            total -= 10
            aces -= 1
        return total


if __name__ == "__main__":
    BlackjackServer().start()