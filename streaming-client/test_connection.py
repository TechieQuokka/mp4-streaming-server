"""
간단한 연결 테스트
"""

import asyncio
from client import StreamingClient


async def test():
    client = StreamingClient()

    try:
        print("서버 연결 시도...")
        await client.connect()

        print("파일 목록 요청...")
        files = await client.list_files()

        print(f"\n=== 수신된 파일 목록 ({len(files)}개) ===")
        for i, filename in enumerate(files, 1):
            print(f"{i}. {filename}")

        print("\n테스트 성공!")

    except Exception as e:
        print(f"오류: {e}")
        import traceback
        traceback.print_exc()

    finally:
        await client.disconnect()


if __name__ == '__main__':
    asyncio.run(test())
