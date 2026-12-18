#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""发布文章到目标平台（当前：微信公众号草稿箱）——先审阅，再确认。

  python scripts/publish.py --dir <workspace>                  # 生成审阅快照与本地预览，不推送
  python scripts/publish.py --dir <workspace> --confirm <rev>  # 只推送审阅过的同一版本

必须显式指定工作区；存在 error 时审阅需显式 --force，确认时也需再次 --force。
"""
import argparse
import sys
from datetime import datetime
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from lib import console as console_mod  # noqa: E402
console_mod.setup()
from lib import workspace, markdown, validators, style as style_mod, wechat_api  # noqa: E402
from lib import state as state_mod  # noqa: E402
from lib import publish_review  # noqa: E402
from lib.platforms import get_adapter, list_platforms  # noqa: E402


def main():
    ap = argparse.ArgumentParser(description="发布到平台（默认微信草稿箱）")
    ap.add_argument("--dir", required=True, help="文章工作区目录（必填，避免误推最新一篇）")
    ap.add_argument("--platform", default=None, help="目标平台")
    ap.add_argument("--theme", default=None, help="本次审阅/推送使用的主题（不写回 meta）")
    ap.add_argument("--digest", default="", help="摘要（留空自动取首段）")
    ap.add_argument("--cover", default="", help="封面图路径（默认自动生成 assets/cover.png）")
    ap.add_argument("--appid", default=None)
    ap.add_argument("--appsecret", default=None)
    ap.add_argument("--no-comment", action="store_true", help="关闭留言")
    ap.add_argument("--force", action="store_true", help="质检有 error 时仍强制推送（审阅与确认都要带）")
    ap.add_argument("--confirm", metavar="REVISION", default=None,
                    help="确认推送指定审阅版本（不带则只生成审阅预览，不推送）")
    ap.add_argument("--new-draft", action="store_true", help="即使已有草稿，也另建一份")
    args = ap.parse_args()

    try:
        ws = workspace.resolve_workspace(args.dir)
    except FileNotFoundError as e:
        print(f"✗ {e}")
        raise SystemExit(1)
    meta = workspace.load_meta(ws)
    platform = args.platform or meta.get("platform") or "wechat"
    try:
        adapter = get_adapter(platform)
    except KeyError as e:
        print(f"✗ {e.args[0] if e.args else e}")
        raise SystemExit(1)
    article = ws / "article.md"
    if not article.exists():
        print(f"✗ 缺少文章源文件：{article}\n  请先写作，或运行 python scripts/new_article.py --title \"...\"")
        raise SystemExit(1)

    if not adapter.publish_ready:
        print(f"[{adapter.display_name}] 通道为预留状态，尚未实现发布能力。")
        print("已可先构建该平台草稿：python scripts/build.py --platform", platform)
        if platform == "xiaohongshu":
            print("小红书图文卡片：python scripts/xhs_cards.py --dir <workspace>")
        sys.exit(2)

    # 发布门禁：error 阻断，warn/info 放行
    blocks = markdown.parse(article.read_text(encoding="utf-8"))
    try:
        style = style_mod.resolve(meta.get("style"))
    except FileNotFoundError as e:
        # 风格缺失不静默：作为 warn 留进审阅快照，推送前用户可见
        print(f"[警告] {e}，改用默认风格")
        style = style_mod.resolve()
        findings_extra = [("warn", "style-missing",
                           f"{e}；本次实际使用默认风格「{style.get('label', style.get('id'))}」")]
    else:
        findings_extra = []
    findings = validators.validate(blocks, platform=platform, style=style, workspace=ws)
    findings = findings_extra + findings
    state_mod.warn_unready(meta, ["draft_written"], "publish", force=args.force)

    if args.confirm:
        _confirm(ws, meta, args, adapter, style, findings, platform)
        return

    has_errors = not validators.passed(findings)
    if has_errors:
        print("✗ 质检未通过：")
        for level, _code, msg in findings:
            if level == "error":
                print(f"  · {msg}")
        if not args.force:
            print("  修复后重试；确需推送请重跑审阅并加 --force（确认推送时也要带 --force）")
            sys.exit(1)
        print("  （已指定 --force：审阅预览会标记为强制推送）")
    try:
        report, revision, preview = publish_review.prepare(ws, meta, args, adapter, style, findings)
    except (FileNotFoundError, ValueError) as e:
        print(f"✗ 无法生成审阅：{e}")
        sys.exit(1)
    _meta_r = workspace.load_meta(ws)
    workspace.update_meta(ws, **state_mod.advance(_meta_r, "reviewed"))
    action = (f"更新已有草稿（{report['draft_media_id']}）" if report["action"] == "update"
              else "新建草稿")
    print(f"✓ 审阅预览已生成（尚未推送任何草稿）")
    print(f"  工作区：{ws}")
    print(f"  目标平台：{adapter.display_name}（{platform}） / AppID：{report['appid'] or '（未配置）'}")
    print(f"  动作：{action} / 主题：{report['theme']} / 留言：{'开启' if report['open_comment'] else '关闭'}")
    print(f"  标题：{report['title']} / 作者：{report['author']} / 摘要：{report['digest']}")
    if report["force"]:
        print("  ⚠ 本版本包含 --force（质检有 error 仍推送）")
    print(f"  预览：{preview}")
    cmd = f'python scripts/publish.py --dir "{ws}" --confirm {revision}'
    if args.force:
        cmd += " --force"
    print("确认后推送同一版本：")
    print(f"  {cmd}")
    if args.appid or args.appsecret:
        print("  （审阅时使用了命令行凭证，确认时请传入相同 --appid/--appsecret，或写入 config.json）")
    return


def _confirm(ws, meta, args, adapter, style, findings, platform):
    try:
        report, payload = publish_review.load_reviewed(ws, args.confirm)
    except ValueError as e:
        print(f"✗ {e}")
        sys.exit(1)

    conflicts = []
    if report["platform"] != platform:
        conflicts.append(f"目标平台不一致（审阅为 {report['platform']}，当前为 {platform}）")
    if args.theme is not None and args.theme != report["theme"]:
        conflicts.append(f"主题不一致（审阅为 {report['theme']}，当前传了 {args.theme}）")
    if args.digest and args.digest != report["digest_arg"]:
        conflicts.append("摘要与审阅版本不一致")
    if args.cover:
        current_cover = Path(args.cover)
        if not current_cover.is_absolute():
            current_cover = ws / current_cover
        if str(current_cover.resolve()) != report["cover"]:
            conflicts.append("封面路径与审阅版本不一致")
    if args.no_comment and report["open_comment"]:
        conflicts.append("审阅时留言为开启，确认时不要额外传 --no-comment")
    if args.new_draft and not report["new_draft"]:
        conflicts.append("审阅动作不是 --new-draft，确认时不要额外传 --new-draft")
    if args.force != report["force"]:
        conflicts.append("该审阅版本含强制推送标记，确认时需同样带 --force" if report["force"]
                         else "审阅时未使用 --force，确认时不要额外带 --force")
    if conflicts:
        print("✗ 确认参数与审阅版本不一致：")
        for item in conflicts:
            print(f"  · {item}")
        print("  请重新运行审阅命令，确认一致后再推送")
        sys.exit(1)

    try:
        publish_review.verify_current(ws, meta, adapter, style, findings, report)
    except ValueError as e:
        print(f"✗ {e}")
        sys.exit(1)

    appid, appsecret = wechat_api.resolve_credentials(args.appid, args.appsecret)
    if not report["appid"] or appid != report["appid"]:
        print("✗ 公众号 appid 与审阅目标不一致（或审阅时未配置）；请配置凭证后重新审阅")
        sys.exit(1)
    if not appsecret:
        print("✗ 缺少 appsecret：请在 config.json 配置或传入 --appsecret")
        sys.exit(1)

    action = (f"更新已有草稿（{report['draft_media_id']}）" if report["action"] == "update"
              else "新建草稿")
    print(f"→ 目标平台：{adapter.display_name}（{platform}） / 动作：{action} / 主题：{report['theme']}")
    print(f"→ 工作区：{ws} / 审阅版本：{args.confirm}")
    try:
        result = adapter.publish_reviewed(report, payload, (appid, appsecret))
    except NotImplementedError as e:
        print(f"✗ {e}")
        sys.exit(2)
    except ValueError as e:
        print(f"✗ 发布前检查未通过：{e}")
        sys.exit(1)
    except Exception as e:  # noqa: BLE001
        print(f"✗ 发布失败：{e}")
        print("  提示：常见原因——appid/appsecret 未配置、或公网 IP 未加入白名单（40164）。")
        sys.exit(1)

    forced = bool(report["force"])
    _meta = workspace.load_meta(ws)
    _meta = state_mod.advance(_meta, "published")
    _meta.update(
        status="draft_pushed", title=result["title"],
        draft_media_id=result["media_id"],
        draft_pushed_at=datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
        draft_push_forced=forced,
        draft_review_revision=args.confirm,
        draft_theme=report["theme"],
    )
    workspace.update_meta(ws, **_meta)
    action_text = "已更新草稿" if result["action"] == "updated" else "已新建草稿"
    force_note = "（强制推送）" if forced else ""
    print(f"✓ {action_text}{force_note}，不会自动群发。media_id={result['media_id']}")
    print(f"  标题：{result.get('title')}  正文长度：{result.get('chars')}")
    print("  请到公众号后台/订阅号助手预览确认后手动发布。")


if __name__ == "__main__":
    main()
