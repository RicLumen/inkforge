"""Local OCR for a portrait recording of a continuously scrolling reader."""
import sys


def read_video(path, crop=None):
    try:
        import cv2
        from rapidocr_onnxruntime import RapidOCR
    except ImportError as exc:
        raise ValueError("请用 Python 3.10–3.12 安装 rapidocr_onnxruntime==1.4.4 后再导入录屏。") from exc

    top, bottom = crop or (10, 6)
    if min(top, bottom) < 0 or top + bottom >= 70:
        raise ValueError("裁剪百分比须为非负数，且合计小于 70。")
    if not path.is_file():
        raise ValueError("找不到本地录屏文件。")
    cap = cv2.VideoCapture(str(path.resolve()))
    try:
        if not cap.isOpened():
            raise ValueError("无法打开录屏，请转为 MP4（H.264）重试。")
        ocr = RapidOCR(use_cls=False, intra_op_num_threads=2, inter_op_num_threads=1)
        strips = scroll_strips(cap, top, bottom)
        return recognize(strips, ocr)
    except cv2.error as exc:
        raise ValueError("无法处理视频画面，请检查方向和裁剪区域。") from exc
    finally:
        cap.release()


def scroll_strips(cap, top, bottom):
    """Match a band of text, keeping only new rows. Do not jump across missing screens."""
    import cv2

    fps = cap.get(cv2.CAP_PROP_FPS) or 30
    step = max(1, round(fps / 6))
    frames = int(cap.get(cv2.CAP_PROP_FRAME_COUNT))
    anchor = None
    pending = None
    index = 0
    while cap.grab():
        index += 1
        if (index - 1) % step and index != frames:
            continue
        ok, frame = cap.retrieve()
        if not ok:
            raise ValueError(f"录屏在第 {index / fps:.1f} 秒解码失败。")
        height, width = frame.shape[:2]
        if width >= height:
            raise ValueError("需要竖屏录屏，请检查视频方向。")
        frame = frame[height * top // 100:height * (100 - bottom) // 100]
        gray = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)
        if cv2.mean(gray)[0] < 128:
            gray = 255 - gray
        h = len(gray)
        # Compress horizontally only, retaining exact vertical pixel offsets.
        narrow = cv2.resize(gray, (160, h), interpolation=cv2.INTER_AREA)
        if anchor is None:
            yield gray
            anchor = narrow
            continue
        start = h * 2 // 3
        band = anchor[start:h * 19 // 20]
        if band.std() < 3:
            start = h // 3
            band = anchor[start:h * 2 // 3]
        if band.std() < 3:
            raise ValueError("画面缺少可辨识的文字，请检查裁剪区域和录屏内容。")
        scores = cv2.matchTemplate(narrow, band, cv2.TM_CCOEFF_NORMED)
        _, score, _, (_, y) = cv2.minMaxLoc(scores)
        shift = start - y
        if score < 0.80 or shift < -3:
            raise ValueError(f"第 {index / fps:.1f} 秒画面无法衔接，请检查跳页、回滚、弹窗或固定栏。")
        if shift >= h // 3:
            yield gray[-shift:]
            anchor, pending = narrow, None
        elif shift > 0:
            pending = gray[-shift:]
        else:
            pending = None
    if anchor is None:
        raise ValueError("录屏中没有可读画面。")
    if frames > index + step:
        raise ValueError(f"视频在第 {index / fps:.1f} 秒提前中断，请检查文件。")
    if pending is not None:
        yield pending


def recognize(strips, ocr):
    """Split at whitespace between text rows, never at a frame boundary."""
    import cv2
    import numpy as np

    lines = []
    carry = None
    for strip in strips:
        gray = strip if carry is None else np.vstack((carry, strip))
        _, mask = cv2.threshold(gray, 0, 255, cv2.THRESH_BINARY_INV | cv2.THRESH_OTSU)
        ink = np.count_nonzero(mask, axis=1) > max(2, gray.shape[1] // 250)
        # Bridge small gaps within individual glyphs such as 二.
        rows = np.flatnonzero(ink)
        if not len(rows):
            carry = None
            continue
        gaps = np.flatnonzero(np.diff(rows) > max(3, gray.shape[1] // 90)) + 1
        spans = np.split(rows, gaps)
        carry = None
        if spans[-1][-1] >= len(gray) - gray.shape[1] // 90:
            carry = gray[spans.pop()[0]:].copy()
        for span in spans:
            if len(span) < 3:
                continue
            line = gray[span[0]:span[-1] + 1]
            cols = np.flatnonzero(mask[span[0]:span[-1] + 1].any(axis=0))
            pad = max(3, len(line) // 6)
            line = cv2.copyMakeBorder(line[:, cols[0]:cols[-1] + 1], pad, pad, pad, pad,
                                      cv2.BORDER_CONSTANT, value=255)
            result, _ = ocr(line, use_det=False, use_cls=False)
            if result and result[0][0].strip():
                lines.append((result[0][0].strip(), cols[0], cols[-1], len(line)))
    if carry is not None:
        print("注意：末行可能被裁切，请核对结尾或减小底部裁剪比例。", file=sys.stderr)
    if not lines:
        raise ValueError("录屏中没有识别到文字。")
    # A full-width line followed by a non-indented one usually wraps mid-paragraph.
    left = min(row[1] for row in lines)
    right = max(row[2] for row in lines)
    paragraphs = []
    for i, (text, start, _, height) in enumerate(lines):
        if (i and not paragraphs[-1].endswith(tuple("。？！…！”’!?"))
                and start - left < height and right - lines[i - 1][2] < height * 1.6):
            paragraphs[-1] += text
        else:
            paragraphs.append(text)
    return "\n".join(paragraphs)
