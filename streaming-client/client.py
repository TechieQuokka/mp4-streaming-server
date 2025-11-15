"""
스트리밍 클라이언트
"""

import asyncio
import sys
from typing import List, Optional
from io import BytesIO

from protocol import (
    Message,
    MessageType,
    ListMessage,
    ListResponseMessage,
    RequestMessage,
    RangeRequestMessage,
    DataMessage,
    EofMessage,
    ErrorMessage,
    ProtocolDecoder,
)


class StreamingClient:
    """TCP 스트리밍 클라이언트"""

    def __init__(self, host: str = '127.0.0.1', port: int = 8080):
        self.host = host
        self.port = port
        self.reader: Optional[asyncio.StreamReader] = None
        self.writer: Optional[asyncio.StreamWriter] = None
        self.decoder = ProtocolDecoder()
        self.buffer = BytesIO()
        self.connected = False

    async def connect(self):
        """서버에 연결"""
        try:
            self.reader, self.writer = await asyncio.open_connection(self.host, self.port)
            self.connected = True
            print(f"[OK] 서버 연결 성공: {self.host}:{self.port}")
        except Exception as e:
            print(f"[ERROR] 서버 연결 실패: {e}")
            raise

    async def disconnect(self):
        """서버 연결 종료"""
        if self.writer:
            self.writer.close()
            await self.writer.wait_closed()
            self.connected = False
            print("[INFO] 서버 연결 종료")

    async def send_message(self, message: Message):
        """메시지 전송"""
        if not self.writer:
            raise RuntimeError("Not connected to server")

        data = message.encode()
        self.writer.write(data)
        await self.writer.drain()

    async def receive_message(self) -> Optional[Message]:
        """메시지 수신"""
        if not self.reader:
            raise RuntimeError("Not connected to server")

        while True:
            # 버퍼에서 메시지 디코딩 시도
            msg = self.decoder.decode()
            if msg:
                return msg

            # 더 많은 데이터 읽기 (버퍼 크기 증가)
            data = await self.reader.read(65536)  # 64KB로 증가
            if not data:
                return None  # 연결 종료

            self.decoder.feed(data)

    async def list_files(self) -> List[str]:
        """서버에서 파일 목록 가져오기"""
        print("[INFO] 파일 목록 요청 중...")

        # LIST 메시지 전송
        await self.send_message(ListMessage())

        # LIST_RESPONSE 수신
        response = await self.receive_message()

        if isinstance(response, ListResponseMessage):
            print(f"[OK] 파일 목록 수신: {len(response.files)}개")
            return response.files
        elif isinstance(response, ErrorMessage):
            print(f"[ERROR] 에러: {response.message}")
            return []
        else:
            print(f"[WARN] 예상치 못한 응답: {response}")
            return []

    async def stream_to_callback(self, filename: str, callback):
        """
        파일 스트리밍 (콜백 함수로 청크 전달)
        실시간 재생용
        """
        print(f"[INFO] 스트리밍 시작: {filename}")

        await self.send_message(RequestMessage(filename))

        total_bytes = 0

        while True:
            msg = await self.receive_message()

            if isinstance(msg, DataMessage):
                total_bytes += len(msg.chunk)
                # 콜백 함수 호출
                callback(msg.chunk)

            elif isinstance(msg, EofMessage):
                print(f"\n[OK] 스트리밍 완료: {total_bytes / 1024 / 1024:.2f} MB")
                callback(None)  # 종료 신호
                break

            elif isinstance(msg, ErrorMessage):
                print(f"\n[ERROR] 에러: {msg.message}")
                callback(None)
                break

            else:
                print(f"\n[WARN] 예상치 못한 메시지: {msg}")
                callback(None)
                break


def parse_video_info(filename):
    """
    파일명에서 비디오 정보 파싱
    """
    try:
        name = filename.replace('.mp4', '')
        parts = name.split('_')

        resolution = "Unknown"
        fps = "Unknown"

        for i, part in enumerate(parts):
            if 'uhd' in part.lower() or 'hd' in part.lower() or 'fhd' in part.lower():
                if i + 2 < len(parts):
                    width = parts[i + 1]
                    height = parts[i + 2]
                    if width.isdigit() and height.isdigit():
                        resolution = f"{width}x{height}"
            if 'fps' in part.lower():
                fps_num = part.replace('fps', '').replace('FPS', '')
                if fps_num.isdigit():
                    fps = f"{fps_num}fps"

        return resolution, fps
    except:
        return "Unknown", "Unknown"


async def main():
    """메인 함수 - 파일 목록 확인용"""
    print("\n" + "=" * 80)
    print("  스트리밍 서버 파일 목록")
    print("=" * 80)
    print("\n[INFO] 서버에 연결 중...")

    client = StreamingClient()

    try:
        await client.connect()
        files = await client.list_files()

        if not files:
            print("[ERROR] 사용 가능한 파일이 없습니다.")
            return

        print("\n" + "=" * 80)
        print(f"{'Index':<8} {'파일명':<45} {'해상도':<15} {'FPS':<10}")
        print("-" * 80)

        for i, filename in enumerate(files, 1):
            resolution, fps = parse_video_info(filename)
            print(f"{i:<8} {filename:<45} {resolution:<15} {fps:<10}")

        print("=" * 80)
        print("\n[INFO] 비디오를 재생하려면 'python video_player.py'를 실행하세요.")

    except Exception as e:
        print(f"[ERROR] 오류 발생: {e}")
        import traceback
        traceback.print_exc()

    finally:
        await client.disconnect()


if __name__ == '__main__':
    # Python 3.7+
    asyncio.run(main())
