"""把 PDF 逐页渲染成 PNG，供按图片阅读（扫描版、无文字层的征信报告）。

用法：
    python scripts/render_pdf.py <征信.pdf> <输出目录> [--scale 2.0] [--split]

--split：处理「一页两版」拼版（一张 PDF 页上下各含一个原页，页脚会重复出现），
         按上下各切一半分别输出，文件名 -pNN-a（上）/ -pNN-b（下）。
         判断要不要加：OCR 后同一张图里出现两个「第 n 页，共 m 页」页脚。
"""
import argparse
import pathlib


def render(pdf_path, out_dir, scale=2.0, split=False):
    try:
        import pypdfium2 as pdfium
    except ImportError:
        raise SystemExit("缺少 pypdfium2，无法把 PDF 渲染成图片；请改用电子版或直接看原件")

    out_dir.mkdir(parents=True, exist_ok=True)
    written = []
    with pdfium.PdfDocument(str(pdf_path)) as document:
        for index in range(len(document)):
            page = document[index]
            try:
                bitmap = page.render(scale=scale)
                try:
                    image = bitmap.to_pil()
                finally:
                    bitmap.close()
            finally:
                page.close()
            if split:
                middle = image.height // 2
                parts = {"a": image.crop((0, 0, image.width, middle)),
                         "b": image.crop((0, middle, image.width, image.height))}
                for suffix, part in parts.items():
                    target = out_dir / f"{pdf_path.stem}-p{index + 1:02d}-{suffix}.png"
                    part.save(target)
                    written.append(target)
                    print(target)
            else:
                target = out_dir / f"{pdf_path.stem}-p{index + 1:02d}.png"
                image.save(target)
                written.append(target)
                print(target)
    print(f"共渲染 {len(document) if False else len(written)} 张")
    return written


def main():
    parser = argparse.ArgumentParser(description="把每一页 PDF 渲染成 PNG，按图片阅读")
    parser.add_argument("pdf", type=pathlib.Path)
    parser.add_argument("outdir", type=pathlib.Path)
    parser.add_argument("--scale", type=float, default=2.0, help="放大倍数，2.0 约等于 144dpi")
    parser.add_argument("--split", action="store_true", help="一页两版拼版：上下各切一半")
    args = parser.parse_args()
    render(args.pdf, args.outdir, args.scale, args.split)


if __name__ == "__main__":
    main()
