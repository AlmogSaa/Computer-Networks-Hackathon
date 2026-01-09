import struct

# --- Constants ---
MAGIC_COOKIE = 0xabcddcba
MSG_TYPE_OFFER = 0x2
MSG_TYPE_REQUEST = 0x3
MSG_TYPE_PAYLOAD = 0x4

# UDP Port for clients to listen on (Hardcoded in assignment)
UDP_PORT = 13122

# Game Results
RESULT_WIN = 0x3
RESULT_LOSS = 0x2
RESULT_TIE = 0x1
RESULT_ACTIVE = 0x0

# Suits map for display
SUITS = {0: '♥', 1: '♦', 2: '♣', 3: '♠'}

# --- Packet Packing/Unpacking ---

def pack_offer(server_port, server_name):
    """
    Pack offer message:
    Magic (4B), Type (1B), ServerPort (2B), ServerName (32B)
    Format: !IBH32s (! = Network Big Endian)
    """
    # Pad name to 32 bytes
    name_bytes = server_name.encode('utf-8')[:32].ljust(32, b'\0')
    return struct.pack('!IBH32s', MAGIC_COOKIE, MSG_TYPE_OFFER, server_port, name_bytes)

def unpack_offer(data):
    try:
        # Expected size: 4 + 1 + 2 + 32 = 39 bytes
        if len(data) != 39: return None
        magic, m_type, port, name = struct.unpack('!IBH32s', data)
        if magic != MAGIC_COOKIE or m_type != MSG_TYPE_OFFER: return None
        return port, name.decode('utf-8').rstrip('\0')
    except:
        return None

def pack_request(num_rounds, team_name):
    """
    Pack request message:
    Magic (4B), Type (1B), Rounds (1B), TeamName (32B)
    Format: !IBB32s
    """
    name_bytes = team_name.encode('utf-8')[:32].ljust(32, b'\0')
    return struct.pack('!IBB32s', MAGIC_COOKIE, MSG_TYPE_REQUEST, num_rounds, name_bytes)

def unpack_request(data):
    try:
        if len(data) != 38: return None
        magic, m_type, rounds, name = struct.unpack('!IBB32s', data)
        if magic != MAGIC_COOKIE or m_type != MSG_TYPE_REQUEST: return None
        return rounds, name.decode('utf-8').rstrip('\0')
    except:
        return None

def pack_payload_server(result, rank, suit):
    """
    Server Payload: Magic(4), Type(1), Result(1), Rank(2), Suit(1)
    Total: 9 bytes
    """
    return struct.pack('!IBBHB', MAGIC_COOKIE, MSG_TYPE_PAYLOAD, result, rank, suit)

def unpack_payload_server(data):
    try:
        if len(data) != 9: return None
        magic, m_type, result, rank, suit = struct.unpack('!IBBHB', data)
        if magic != MAGIC_COOKIE or m_type != MSG_TYPE_PAYLOAD: return None
        return result, rank, suit
    except:
        return None

def pack_payload_client(decision):
    """
    Client Payload: Magic(4), Type(1), Decision(5 bytes string)
    Decision is 'Hittt' or 'Stand'
    """
    decision_bytes = decision.encode('utf-8')[:5] # Ensure 5 bytes
    return struct.pack('!IB5s', MAGIC_COOKIE, MSG_TYPE_PAYLOAD, decision_bytes)

def unpack_payload_client(data):
    try:
        if len(data) != 10: return None # 4 + 1 + 5 = 10
        magic, m_type, decision = struct.unpack('!IB5s', data)
        if magic != MAGIC_COOKIE or m_type != MSG_TYPE_PAYLOAD: return None
        return decision.decode('utf-8')
    except:
        return None