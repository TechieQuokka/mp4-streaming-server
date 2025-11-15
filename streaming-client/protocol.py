"""
스트리밍 프로토콜 정의 및 메시지 인코딩/디코딩
"""

import struct
from enum import IntEnum
from typing import Optional, Tuple, List
from io import BytesIO


class MessageType(IntEnum):
    """메시지 타입"""
    LIST = 0x01
    LIST_RESPONSE = 0x02
    REQUEST = 0x03
    RANGE_REQUEST = 0x04
    DATA = 0x05
    EOF = 0x06
    ERROR = 0xFF


class Message:
    """프로토콜 메시지 기본 클래스"""

    def __init__(self, msg_type: MessageType):
        self.msg_type = msg_type

    def encode(self) -> bytes:
        """메시지를 바이트로 인코딩"""
        raise NotImplementedError


class ListMessage(Message):
    """파일 목록 요청 메시지"""

    def __init__(self):
        super().__init__(MessageType.LIST)

    def encode(self) -> bytes:
        # [4바이트 길이][1바이트 타입]
        length = 1  # 타입만
        return struct.pack('>I', length) + struct.pack('B', self.msg_type)


class ListResponseMessage(Message):
    """파일 목록 응답 메시지"""

    def __init__(self, files: List[str]):
        super().__init__(MessageType.LIST_RESPONSE)
        self.files = files

    def encode(self) -> bytes:
        payload = '\n'.join(self.files).encode('utf-8')
        length = 1 + len(payload)
        return struct.pack('>I', length) + struct.pack('B', self.msg_type) + payload


class RequestMessage(Message):
    """파일 전체 요청 메시지"""

    def __init__(self, filename: str):
        super().__init__(MessageType.REQUEST)
        self.filename = filename

    def encode(self) -> bytes:
        filename_bytes = self.filename.encode('utf-8')
        length = 1 + len(filename_bytes)
        return struct.pack('>I', length) + struct.pack('B', self.msg_type) + filename_bytes


class RangeRequestMessage(Message):
    """파일 부분 요청 메시지"""

    def __init__(self, filename: str, start: int, end: int):
        super().__init__(MessageType.RANGE_REQUEST)
        self.filename = filename
        self.start = start
        self.end = end

    def encode(self) -> bytes:
        filename_bytes = self.filename.encode('utf-8')
        length = 1 + 8 + 8 + len(filename_bytes)  # 타입 + start + end + 파일명

        header = struct.pack('>I', length)  # 길이
        msg_type = struct.pack('B', self.msg_type)  # 타입
        range_data = struct.pack('>QQ', self.start, self.end)  # start, end (big-endian unsigned long long)

        return header + msg_type + range_data + filename_bytes


class DataMessage(Message):
    """데이터 청크 메시지"""

    def __init__(self, chunk: bytes):
        super().__init__(MessageType.DATA)
        self.chunk = chunk

    def encode(self) -> bytes:
        length = 1 + len(self.chunk)
        return struct.pack('>I', length) + struct.pack('B', self.msg_type) + self.chunk


class EofMessage(Message):
    """전송 완료 메시지"""

    def __init__(self):
        super().__init__(MessageType.EOF)

    def encode(self) -> bytes:
        length = 1
        return struct.pack('>I', length) + struct.pack('B', self.msg_type)


class ErrorMessage(Message):
    """에러 메시지"""

    def __init__(self, message: str):
        super().__init__(MessageType.ERROR)
        self.message = message

    def encode(self) -> bytes:
        msg_bytes = self.message.encode('utf-8')
        length = 1 + len(msg_bytes)
        return struct.pack('>I', length) + struct.pack('B', self.msg_type) + msg_bytes


class ProtocolDecoder:
    """프로토콜 메시지 디코더"""

    def __init__(self):
        self.buffer = BytesIO()

    def feed(self, data: bytes):
        """버퍼에 데이터 추가"""
        current_pos = self.buffer.tell()
        self.buffer.seek(0, 2)  # EOF로 이동
        self.buffer.write(data)
        self.buffer.seek(current_pos)  # 원래 위치로 복귀

    def decode(self) -> Optional[Message]:
        """버퍼에서 메시지 하나 디코딩"""
        # 최소 5바이트 필요 (길이 4바이트 + 타입 1바이트)
        current_pos = self.buffer.tell()
        remaining = self.buffer.seek(0, 2) - current_pos
        self.buffer.seek(current_pos)

        if remaining < 5:
            return None

        # 길이 읽기
        length_bytes = self.buffer.read(4)
        length = struct.unpack('>I', length_bytes)[0]

        # 전체 메시지가 버퍼에 있는지 확인
        if remaining < 4 + length:
            self.buffer.seek(current_pos)  # 롤백
            return None

        # 메시지 타입 읽기
        msg_type_byte = self.buffer.read(1)
        msg_type = MessageType(struct.unpack('B', msg_type_byte)[0])

        payload_len = length - 1

        # 메시지 타입별 디코딩
        if msg_type == MessageType.LIST:
            return ListMessage()

        elif msg_type == MessageType.LIST_RESPONSE:
            payload = self.buffer.read(payload_len)
            files_str = payload.decode('utf-8')
            files = files_str.split('\n') if files_str else []
            return ListResponseMessage(files)

        elif msg_type == MessageType.REQUEST:
            payload = self.buffer.read(payload_len)
            filename = payload.decode('utf-8')
            return RequestMessage(filename)

        elif msg_type == MessageType.RANGE_REQUEST:
            start, end = struct.unpack('>QQ', self.buffer.read(16))
            filename_bytes = self.buffer.read(payload_len - 16)
            filename = filename_bytes.decode('utf-8')
            return RangeRequestMessage(filename, start, end)

        elif msg_type == MessageType.DATA:
            chunk = self.buffer.read(payload_len)
            return DataMessage(chunk)

        elif msg_type == MessageType.EOF:
            return EofMessage()

        elif msg_type == MessageType.ERROR:
            payload = self.buffer.read(payload_len)
            message = payload.decode('utf-8')
            return ErrorMessage(message)

        else:
            raise ValueError(f"Unknown message type: {msg_type}")

    def clear_processed(self):
        """처리된 데이터 버퍼에서 제거"""
        remaining = self.buffer.read()
        self.buffer = BytesIO(remaining)


if __name__ == '__main__':
    # 간단한 테스트
    print("프로토콜 테스트...")

    # LIST 메시지
    list_msg = ListMessage()
    encoded = list_msg.encode()
    print(f"LIST 인코딩: {encoded.hex()}")

    # REQUEST 메시지
    req_msg = RequestMessage("test.mp4")
    encoded = req_msg.encode()
    print(f"REQUEST 인코딩: {encoded.hex()}")

    # RANGE_REQUEST 메시지
    range_msg = RangeRequestMessage("video.mp4", 1000, 2000)
    encoded = range_msg.encode()
    print(f"RANGE_REQUEST 인코딩: {encoded.hex()}")

    # 디코더 테스트
    decoder = ProtocolDecoder()
    decoder.feed(list_msg.encode())
    decoded = decoder.decode()
    print(f"디코딩된 메시지: {decoded.__class__.__name__}")

    print("✅ 프로토콜 테스트 완료!")
