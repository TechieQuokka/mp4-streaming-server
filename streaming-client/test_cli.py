"""
개선된 CLI 테스트
"""

import asyncio
from client import StreamingClient
from video_player import display_video_list, parse_video_info


async def test():
    print("\n" + "=" * 80)
    print("  CLI 기능 테스트")
    print("=" * 80)
    print("\n[INFO] 서버에 연결 중...")

    client = StreamingClient()

    try:
        await client.connect()

        # 파일 목록 가져오기
        files = await client.list_files()

        if not files:
            print("[ERROR] 사용 가능한 파일이 없습니다.")
            return

        # 새로운 테이블 형태로 파일 목록 표시
        display_video_list(files)

        # 파일 정보 파싱 테스트
        print("\n\n[테스트] 파일명 파싱 결과:")
        print("-" * 80)
        for filename in files:
            resolution, fps = parse_video_info(filename)
            print(f"  {filename}")
            print(f"    -> 해상도: {resolution}, FPS: {fps}")

        print("\n[OK] CLI 기능 테스트 완료!")

    except Exception as e:
        print(f"[ERROR] 오류: {e}")
        import traceback
        traceback.print_exc()

    finally:
        await client.disconnect()


if __name__ == '__main__':
    asyncio.run(test())
