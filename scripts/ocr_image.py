"""对截图/照片做本机 OCR，输出逐行文本与置信度，用来和视觉读数交叉校验。

用法：
    python scripts/ocr_image.py <图片> [--scale 2.0] [--runtime <ocr-runtime 目录>]

为什么要这个脚本：
    模型直接看整页缩略图时，三位数和五位数、0 和 8、1 和 7 很容易看串。
    本机 OCR 是独立的第二个读者——两边读出来一致才写进报告，不一致就标"存疑"。
"""
import argparse
import os
import pathlib
import sys

# rapidocr 的安装目录：优先环境变量 OCR_RUNTIME，其次 ~/.ocr-runtime
CANDIDATE_RUNTIMES = tuple(
    pathlib.Path(p) for p in (
        os.environ.get("OCR_RUNTIME"),
        pathlib.Path.home() / ".ocr-runtime",
    ) if p
)


def load_engine(runtime=None):
    """优先用已安装的 rapidocr_onnxruntime，其次用 OCR_RUNTIME / ~/.ocr-runtime 里的副本。"""
    try:
        from rapidocr_onnxruntime import RapidOCR
        return RapidOCR(intra_op_num_threads=3, inter_op_num_threads=1, det_limit_side_len=1600)
    except ImportError:
        pass
    runtimes = [pathlib.Path(runtime)] if runtime else []
    runtimes += [p for p in CANDIDATE_RUNTIMES if p.is_dir()]
    for candidate in runtimes:
        if not candidate.is_dir():
            continue
        if str(candidate) not in sys.path:
            sys.path.insert(0, str(candidate))
        try:
            from rapidocr_onnxruntime import RapidOCR
            return RapidOCR(intra_op_num_threads=3, inter_op_num_threads=1, det_limit_side_len=1600)
        except ImportError:
            continue
    raise SystemExit("找不到 rapidocr_onnxruntime；用 --runtime 指定 .ocr-runtime 目录，或改用电子版 PDF")


def main():
    parser = argparse.ArgumentParser(description="图片本机 OCR，输出逐行文本与置信度")
    parser.add_argument("image", type=pathlib.Path)
    parser.add_argument("--scale", type=float, default=2.0, help="识别前先放大，默认 2 倍")
    parser.add_argument("--runtime", help="rapidocr 所在目录（含 rapidocr_onnxruntime 包）")
    parser.add_argument("--min-score", type=float, default=0.0, help="低于该置信度的行单独标出")
    args = parser.parse_args()

    from PIL import Image, ImageOps
    engine = load_engine(args.runtime)
    with Image.open(args.image) as source:
        image = ImageOps.exif_transpose(source).convert("RGB")
    if args.scale and args.scale != 1:
        image = image.resize((round(image.width * args.scale), round(image.height * args.scale)),
                             Image.Resampling.LANCZOS)

    boxes, _ = engine(image, use_cls=True)
    for points, text, score in boxes or []:
        left = min(x for x, _ in points)
        top = min(y for _, y in points)
        flag = "  ← 置信度低" if float(score) < max(args.min_score, 0.900) else ""
        print(f"{int(top):5d} {int(left):5d} {float(score):.3f}  {text}{flag}")


if __name__ == "__main__":
    main()
