# -*- coding: utf-8 -*-
"""把模板、Three.js、几何包与交互脚本合成单文件离线 HTML。

用法：
  python build_single_html.py --template template.html --three three.umd.min.js \
      --geom geom.js --app app.js --out demo.html

模板中需保留占位注释：/*__THREE_UMD__*/ 、/*__GEOM_JS__*/ 、/*__APP_JS__*/
（可直接复制 assets/demo_template.html 作为起点）。
"""
import argparse
import os


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--template", required=True)
    ap.add_argument("--three", required=True)
    ap.add_argument("--geom", required=True)
    ap.add_argument("--app", required=True)
    ap.add_argument("--out", required=True)
    args = ap.parse_args()

    tpl = open(args.template, encoding="utf-8").read()
    three = open(args.three, encoding="utf-8").read()
    geom = open(args.geom, encoding="utf-8").read()
    app = open(args.app, encoding="utf-8").read()
    # 使用函数替换，避免内联 JS 中的 \g 或 \1 被 re.sub 解释
    out = (tpl.replace("/*__THREE_UMD__*/", lambda: three)
              .replace("/*__GEOM_JS__*/", lambda: geom)
              .replace("/*__APP_JS__*/", lambda: app))
    os.makedirs(os.path.dirname(os.path.abspath(args.out)), exist_ok=True)
    open(args.out, "w", encoding="utf-8").write(out)
    print("生成", args.out, round(os.path.getsize(args.out) / 1048576, 2), "MB")


if __name__ == "__main__":
    main()
