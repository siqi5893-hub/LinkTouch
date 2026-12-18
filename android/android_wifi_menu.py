"""Interactive Wi-Fi ADB connection menu for 灵触 LinkTouch Android."""

from __future__ import annotations

import os
import sys

import android_helpers as ah


def _clear() -> None:
    os.system("cls" if os.name == "nt" else "clear")


def main() -> None:
    while True:
        _clear()
        print("============================================")
        print("       灵触 LinkTouch 安卓无线调试 (Wi-Fi ADB)")
        print("============================================")
        print()
        print("  [1] 插线一键转无线（自动取 IP 并连接，成功后可拔线）")
        print("  [2] Android 11+ 纯无线配对连接（无需插线，输入配对码）")
        print("  [3] 直接连接已知地址（例如 192.168.1.100:5555）")
        print("  [4] 断开所有无线连接")
        print("  [5] 查看当前已连接设备与自检 (doctor)")
        print("  [0] 退出")
        print()
        choice = input("请选择操作编号 [0-5]: ").strip()

        if choice == "0":
            return
        elif choice == "1":
            print("\n正在将 USB 设备切换为无线调试模式...")
            try:
                addr = ah.wifi_setup(5555)
                print(f"[OK] 安卓无线调试已连接: {addr}")
                print("现在可以直接拔掉 USB 数据线，继续使用 http://127.0.0.1:8771 或脚本控制。")
            except Exception as exc:
                print(f"[FAIL] {exc}")
        elif choice == "2":
            print("\n请在手机进入：设置 → 开发者选项 → 无线调试 → 使用配对码配对设备")
            pair_addr = input("请输入配对 IP 和端口 (例如 192.168.1.100:37123): ").strip()
            pair_code = input("请输入 6 位配对码: ").strip()
            if not pair_addr or not pair_code:
                print("[提示] 配对地址和配对码不能为空。")
            else:
                try:
                    print(ah.wifi_pair(pair_addr, pair_code))
                    print("\n配对完成！请看手机“无线调试”主页面显示的“IP 地址和端口”：")
                    conn_addr = input("请输入连接 IP 和端口 (例如 192.168.1.100:41234): ").strip()
                    if conn_addr:
                        addr = ah.wifi_connect(conn_addr)
                        print(f"[OK] 已连接无线设备: {addr}")
                    else:
                        print("[提示] 连接地址不能为空。")
                except Exception as exc:
                    print(f"[FAIL] {exc}")
        elif choice == "3":
            conn_addr = input("\n请输入手机 IP:端口 (省略端口默认 5555): ").strip()
            if not conn_addr:
                print("[提示] IP 地址不能为空。")
            else:
                try:
                    addr = ah.wifi_connect(conn_addr)
                    print(f"[OK] 已连接无线设备: {addr}")
                except Exception as exc:
                    print(f"[FAIL] {exc}")
        elif choice == "4":
            print("\n" + (ah.wifi_disconnect() or "已断开无线连接"))
        elif choice == "5":
            print()
            ah.doctor()
        else:
            print("\n[提示] 请输入 0-5 之间的数字。")

        input("\n按回车键返回菜单...")


if __name__ == "__main__":
    main()
