import hashlib
import json
import sys
from pathlib import Path
from zipfile import ZIP_DEFLATED, ZipFile

root = Path(__file__).resolve().parent
FILES = (
    "plugin.json",
    "ui/lyrics.json",
)
# 与宿主 PlayerLayout 的上限一致
MAX_DEPTH = 8
MAX_NODES = 128
MAX_ANIMATIONS = 16

FORBIDDEN_BY_AREA = {
    "desktop.lyricsView": {"miniLyric", "lyricsCard", "moreButton", "sourceLabel"},
}


def walk_nodes(node, depth=1):
    if depth > MAX_DEPTH:
        raise ValueError(f"层级超过 {MAX_DEPTH}")
    yield node, depth
    for child in node.get("children", []):
        yield from walk_nodes(child, depth + 1)


def check_required(area, layout):
    nodes = list(walk_nodes(layout))
    node_count = len(nodes)
    if node_count > MAX_NODES:
        raise ValueError(f"{area}: 节点超过 {MAX_NODES}（当前 {node_count}）")

    anim_count = sum(1 for node, _ in nodes if node.get("animation") is not None)
    if anim_count > MAX_ANIMATIONS:
        raise ValueError(f"{area}: 动效节点超过 {MAX_ANIMATIONS}（当前 {anim_count}）")

    forbidden = FORBIDDEN_BY_AREA.get(area, set())
    for node, _ in nodes:
        node_type = node.get("type")
        if node_type in forbidden:
            raise ValueError(f"{area}: 不支持组件 {node_type}")

    if area == "desktop.lyricsView":
        lyrics_count = sum(1 for node, _ in nodes if node.get("type") == "lyricsView")
        if lyrics_count != 1:
            raise ValueError(f"{area}: 必须包含且仅包含 1 个 lyricsView（当前 {lyrics_count}）")

    max_depth = max(depth for _, depth in nodes)
    return node_count, max_depth


def check_layouts():
    manifest = json.loads((root / "plugin.json").read_text(encoding="utf-8"))
    for area, file in manifest["contributes"]["playerLayouts"].items():
        data = json.loads((root / file).read_text(encoding="utf-8"))
        layout = data.get("layout")
        if not isinstance(layout, dict):
            raise ValueError(f"{file}: 缺少有效的 layout 对象")
        count, depth = check_required(area, layout)
        print(f"{area}: {count} 个节点, 最大层级 {depth}")


def main():
    try:
        check_layouts()
    except (OSError, ValueError, KeyError, json.JSONDecodeError) as error:
        print(f"布局校验失败：{error}", file=sys.stderr)
        return 1

    out = root / "apple-player.melodiaplugin"
    with ZipFile(out, "w", ZIP_DEFLATED) as package:
        for name in FILES:
            package.write(root / name, name)

    data = out.read_bytes()
    print(out)
    print(f"sha256 {hashlib.sha256(data).hexdigest()}")
    print(f"size {len(data)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
