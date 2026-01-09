import socket
import protocol
import sys

# Configuration
TEAM_NAME = "AckOfSpades"
BUFFER_SIZE = 1024
RANK_MAP = {1: 'Ace', 11: 'Jack', 12: 'Queen', 13: 'King'}


class BlackjackClient:
    def start(self):
        """Main Loop"""
        while True:
            rounds_input = input("How many rounds do you want to play? ")
            if not rounds_input.isdigit():
                rounds = 1
            else:
                rounds = int(rounds_input)

            print("Client started, listening for offer requests...")

            server_ip, server_port, server_name = self.listen_for_offer()
            print(f"Received offer from {server_ip}")

            self.connect_and_play(server_ip, server_port, rounds)

    def listen_for_offer(self):
        udp_sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        try:
            udp_sock.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEPORT, 1)
        except:
            udp_sock.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)

        udp_sock.bind(("", protocol.UDP_PORT))

        while True:
            data, addr = udp_sock.recvfrom(BUFFER_SIZE)
            offer = protocol.unpack_offer(data)

            if offer:
                server_port, server_name = offer
                udp_sock.close()
                return addr[0], server_port, server_name

    def connect_and_play(self, ip, port, rounds):
        print(f"Connecting to {ip}:{port}...")
        sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)

        try:
            sock.connect((ip, port))
            sock.sendall(protocol.pack_request(rounds, TEAM_NAME))
            self.play_game(sock, rounds)

        except ConnectionResetError:
            print("Server disconnected (Connection Reset).")
        except Exception as e:
            print(f"Connection error: {e}")
        finally:
            sock.close()

    def play_game(self, conn, total_rounds):
        wins = 0
        rounds_played = 0

        # State Variables
        my_cards_sum = 0
        my_aces_count = 0  # --- תיקון: מעקב אחרי אסים ---
        cards_received_counter = 0
        my_turn = True

        while rounds_played < total_rounds:
            try:
                data = conn.recv(BUFFER_SIZE)
                if not data: break

                offset = 0
                while offset + 9 <= len(data):
                    packet = data[offset:offset + 9]
                    offset += 9

                    parsed = protocol.unpack_payload_server(packet)
                    if not parsed: continue
                    result, rank, suit = parsed
                    card_str = self.get_card_str(rank, suit)

                    # --- End of Round ---
                    if result != protocol.RESULT_ACTIVE:
                        # שיפור: אם נשרפנו והשרת שלח את הקלף האחרון ששרף אותנו
                        if rank != 0:
                            print(f"Drawn card: {card_str}")

                        if result == protocol.RESULT_WIN:
                            print(f"Round Result: WIN")
                            wins += 1
                        elif result == protocol.RESULT_TIE:
                            print(f"Round Result: TIE")
                            wins += 1
                        else:
                            print(f"Round Result: LOSS")

                        rounds_played += 1

                        # Reset for next round
                        my_cards_sum = 0
                        my_aces_count = 0  # איפוס אסים
                        cards_received_counter = 0
                        my_turn = True

                        if rounds_played == total_rounds:
                            win_rate = wins / total_rounds if total_rounds > 0 else 0
                            print(f"Finished playing {total_rounds} rounds, win rate: {win_rate:.2f}")
                            return

                    # --- Active Game ---
                    else:
                        cards_received_counter += 1

                        # לוגיקה לעדכון סכום עם טיפול באסים
                        val = 0
                        if rank == 1:  # Ace
                            val = 11
                            # --- תיקון: שומרים את האס בזיכרון רק אם זה קלף שלי ---
                            # (קלף 3 הוא של הדילר, קלפים 4+ הם שלי רק אם my_turn=True)
                            if cards_received_counter <= 2 or (cards_received_counter > 3 and my_turn):
                                my_aces_count += 1
                        elif rank >= 10:
                            val = 10
                        else:
                            val = rank

                        # עדכון הסכום רק אם זה קלף שלי
                        if cards_received_counter <= 2 or (cards_received_counter > 3 and my_turn):
                            my_cards_sum += val
                            # --- תיקון: הנמכת האס מ-11 ל-1 אם עברנו את 21 ---
                            while my_cards_sum > 21 and my_aces_count > 0:
                                my_cards_sum -= 10
                                my_aces_count -= 1

                        # הדפסות ולוגיקת משחק
                        if cards_received_counter <= 2:
                            print(f"Your card: {card_str}")

                        elif cards_received_counter == 3:
                            print(f"Dealer's card: {card_str}")
                            action = self.handle_input(conn, my_cards_sum)
                            if action == 'stand': my_turn = False

                        else:
                            if my_turn:
                                print(f"Your card: {card_str}")

                                if my_cards_sum > 21:
                                    # עכשיו זה Bust אמיתי (גם אחרי שהפכנו אס ל-1)
                                    # לא מבקשים קלט, מחכים להודעת LOSS מהשרת
                                    pass
                                else:
                                    action = self.handle_input(conn, my_cards_sum)
                                    if action == 'stand': my_turn = False
                            else:
                                print(f"Dealer draws: {card_str}")

            except OSError:
                break

    def handle_input(self, conn, current_sum):
        if current_sum == 21:
            conn.sendall(protocol.pack_payload_client("Stand"))
            return 'stand'

        while True:
            move = input(f"Sum: {current_sum}. Hit or Stand? ").lower()
            if move in ['h', 'hit']:
                conn.sendall(protocol.pack_payload_client("Hittt"))
                return 'hit'
            elif move in ['s', 'stand']:
                conn.sendall(protocol.pack_payload_client("Stand"))
                return 'stand'

    def get_card_str(self, rank, suit):
        r_str = RANK_MAP.get(rank, str(rank))
        s_str = protocol.SUITS.get(suit, '?')
        return f"{r_str}{s_str}"


if __name__ == "__main__":
    client = BlackjackClient()
    client.start()