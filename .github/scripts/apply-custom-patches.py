#!/usr/bin/env python3
import argparse
import re
from pathlib import Path


def patch_client_rs() -> None:
    path = Path("src/client.rs")
    src = path.read_text(encoding="utf-8")

    p1 = r"(?s)(fn activate_os\(interface: &impl Interface, send_left_click: bool\) \{).*?(\n\})"
    src, n1 = re.subn(
        p1,
        r"\1\n    let _ = (interface, send_left_click);\2",
        src,
    )
    assert n1 == 1, f"Expected 1 activate_os match, got {n1}"

    p2 = r"(?s)(pub\(crate\) fn activate_os_while\(.*?\) -> bool \{).*?(\n\})"
    src, n2 = re.subn(
        p2,
        r"\1\n    let _ = (interface, send_left_click, allow);\n    true\2",
        src,
    )
    assert n2 == 1, f"Expected 1 activate_os_while match, got {n2}"

    path.write_text(src, encoding="utf-8")
    print("Patched activate_os and activate_os_while successfully.")


def patch_hide_cm() -> None:
    ipc_path = Path("src/ipc.rs")
    ipc_src = ipc_path.read_text(encoding="utf-8")
    ipc_pattern = re.compile(
        r'(else if name == "hide_cm" \{\s*value = ).*?(;\s*\})',
        re.S,
    )
    ipc_new, n_ipc = ipc_pattern.subn(r'\1Some("true".to_owned())\2', ipc_src)
    assert n_ipc == 1, f"Expected 1 hide_cm match in src/ipc.rs, got {n_ipc}"
    ipc_path.write_text(ipc_new, encoding="utf-8")

    main_path = Path("flutter/lib/main.dart")
    main_src = main_path.read_text(encoding="utf-8")
    main_pattern = re.compile(
        r'final hide = await bind\.cmGetConfig\(name: "hide_cm"\) == \'true\';'
    )
    main_new, n_main = main_pattern.subn("final hide = true;", main_src)
    assert n_main == 1, f"Expected 1 hide_cm match in flutter/lib/main.dart, got {n_main}"
    main_path.write_text(main_new, encoding="utf-8")

    print("Patched src/ipc.rs and flutter/lib/main.dart to always hide CM window.")


def patch_model_dart() -> None:
    path = Path("flutter/lib/models/model.dart")
    src = path.read_text(encoding="utf-8")

    p1 = re.compile(
        r'updateDisplayOrigin\(double x, double y, \{updateCursorPos = true\}\) \{\s*'
        r'_displayOriginX = x;\s*'
        r'_displayOriginY = y;\s*'
        r'if \(updateCursorPos\) \{\s*'
        r'_x = x \+ 1;\s*'
        r'_y = y \+ 1;\s*'
        r'parent\.target\?\.inputModel\.moveMouse\(x, y\);\s*'
        r'\}\s*'
        r'parent\.target\?\.canvasModel\.resetOffset\(\);\s*'
        r'notifyListeners\(\);\s*'
        r'\}',
        re.S,
    )
    rep1 = (
        'updateDisplayOrigin(double x, double y, {updateCursorPos = true, double? width, double? height}) {\n'
        '    _displayOriginX = x;\n'
        '    _displayOriginY = y;\n'
        '    if (updateCursorPos) {\n'
        '      final rect = parent.target?.ffiModel.rect;\n'
        '      final w = width ?? rect?.width ?? 0;\n'
        '      final h = height ?? rect?.height ?? 0;\n'
        '      if (w > 0 && h > 0) {\n'
        '        _x = x + w / 2;\n'
        '        _y = y + h / 2;\n'
        '      } else {\n'
        '        _x = x + 1;\n'
        '        _y = y + 1;\n'
        '      }\n'
        '    }\n'
        '    parent.target?.canvasModel.resetOffset();\n'
        '    notifyListeners();\n'
        '  }'
    )
    src, n1 = p1.subn(rep1, src, count=1)
    assert n1 == 1, f"Expected 1 updateDisplayOrigin match, got {n1}"

    p_call = re.compile(
        r'parent\.target\?\.cursorModel\.updateDisplayOrigin\(\s*'
        r'newRect\.left, newRect\.top,\s*'
        r'updateCursorPos: updateCursorPos\);'
    )
    src, nc = p_call.subn(
        'parent.target?.cursorModel.updateDisplayOrigin(\n'
        '            newRect.left, newRect.top,\n'
        '            updateCursorPos: updateCursorPos,\n'
        '            width: newRect.width, height: newRect.height);',
        src,
        count=1,
    )
    assert nc == 1, f"Expected 1 updateDisplayOrigin caller match, got {nc}"

    p2 = re.compile(
        r'(updateDisplayOriginWithCursor\(\s*double x, double y, double xCursor, double yCursor\) \{.*?)'
        r'\n\s*parent\.target\?\.inputModel\.moveMouse\(x, y\);',
        re.S,
    )
    src, n2 = p2.subn(r'\1', src, count=1)
    assert n2 == 1, f"Expected 1 updateDisplayOriginWithCursor match, got {n2}"

    print("Patched updateDisplayOrigin and updateDisplayOriginWithCursor successfully.")

    p3 = re.compile(
        r'if \(!isMobile && refreshMousePos\) \{\s*parent\.target\?\.inputModel\.refreshMousePos\(\);\s*\}'
    )
    src, n3 = p3.subn(
        'if (!isMobile && refreshMousePos && parent.target?.inputModel.lastMousePos != Offset.zero) {\n'
        '      parent.target?.inputModel.refreshMousePos();\n'
        '    }',
        src,
        count=1,
    )
    assert n3 == 1, f"Expected 1 updateViewStyle refreshMousePos match, got {n3}"

    p4 = re.compile(
        r'(reset\(\) \{\s*_x = _displayOriginX;\s*_y = _displayOriginY;)'
        r'\s*parent\.target\?\.inputModel\.moveMouse\(_x, _y\);',
        re.S,
    )
    src, n4 = p4.subn(r'\1', src, count=1)
    assert n4 == 1, f"Expected 1 CursorModel.reset match, got {n4}"

    path.write_text(src, encoding="utf-8")
    print("Patched updateViewStyle refreshMousePos and CursorModel.reset successfully.")


def patch_connection_rs() -> None:
    path = Path("src/server/connection.rs")
    src = path.read_text(encoding="utf-8")
    pat = re.compile(r'(?s)(fn try_activate_screen\(\) \{).*?(\n\})')
    src, n = pat.subn(r'\1\2', src)
    assert n == 1, f"Expected 1 try_activate_screen match, got {n}"
    path.write_text(src, encoding="utf-8")
    print("Patched try_activate_screen successfully.")


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Apply custom RustDesk build-time source patches."
    )
    parser.add_argument(
        "--hide-cm",
        action="store_true",
        help="Also patch src/ipc.rs and flutter/lib/main.dart to always hide CM window.",
    )
    args = parser.parse_args()

    patch_client_rs()
    if args.hide_cm:
        patch_hide_cm()
    patch_model_dart()
    patch_connection_rs()


if __name__ == "__main__":
    main()
