"""
개선된 CLI 테스트 (단순 버전 - OpenCV 없이)
"""

import asyncio
from client import StreamingClient


def parse_video_info(filename):
    """
    파일명에서 비디오 정보 파싱
    예: 1390942-uhd_4096_2160_24fps.mp4 -> (4096x2160, 24fps)
    """
    try:
        # 확장자 제거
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


def display_video_list(files):
    """
    비디오 목록을 테이블 형태로 표시
    """
    print("\n" + "=" * 80)
    print("  사용 가능한 비디오 목록")
    print("=" * 80)
    print(f"{'Index':<8} {'파일명':<45} {'해상도':<15} {'FPS':<10}")
    print("-" * 80)

    for i, filename in enumerate(files, 1):
        resolution, fps = parse_video_info(filename)
        print(f"{i:<8} {filename:<45} {resolution:<15} {fps:<10}")

    print("=" * 80)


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
