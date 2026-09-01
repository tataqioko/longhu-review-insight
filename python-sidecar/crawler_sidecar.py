#!/usr/bin/env python
"""Private MediaCrawler runtime invoked by the Tauri process."""

from __future__ import annotations

import argparse
import asyncio
import json
import os
import sys
import traceback
from pathlib import Path
from typing import Any


SUPPORTED_PLATFORMS = ("xhs", "dy", "ks", "bili", "wb", "tieba", "zhihu")
MODEL_REPOSITORY_DIR = "models--Qdrant--bge-small-zh-v1.5"


def _configure_stdio() -> None:
    for stream in (sys.stdout, sys.stderr):
        if stream and hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8", errors="replace")


_configure_stdio()


def _bundle_root() -> Path:
    frozen_root = getattr(sys, "_MEIPASS", None)
    if frozen_root:
        return Path(frozen_root).resolve()
    project_root = Path(__file__).resolve().parents[1]
    repository_media_root = project_root / "mediacrawler"
    if repository_media_root.is_dir():
        return repository_media_root
    return project_root.parent / "mediacrawler"


def _media_root() -> Path:
    bundle_root = _bundle_root()
    bundled_media = bundle_root / "mediacrawler_runtime"
    return bundled_media if bundled_media.is_dir() else bundle_root


def _prepend_path(path: Path) -> None:
    current = os.environ.get("PATH", "")
    os.environ["PATH"] = f"{path}{os.pathsep}{current}" if current else str(path)


def _model_cache_ready(model_cache_dir: Path) -> bool:
    snapshots_dir = model_cache_dir.joinpath(MODEL_REPOSITORY_DIR, "snapshots")
    required_files = ("config.json", "model_optimized.onnx", "tokenizer.json")
    return any(
        all((snapshot / filename).is_file() for filename in required_files)
        for snapshot in snapshots_dir.glob("*")
        if snapshot.is_dir()
    )


def _prepare_runtime(args: argparse.Namespace) -> dict[str, Path]:
    media_root = _media_root()
    data_dir = Path(args.data_dir).resolve()
    profile_dir = Path(args.profile_dir).resolve()
    cache_dir = Path(args.cache_dir).resolve()
    temp_dir = Path(args.temp_dir).resolve()
    browser_dir = Path(args.browser_dir).resolve() if args.browser_dir else None
    node_dir = Path(args.node_dir).resolve() if args.node_dir else None
    model_dir = Path(args.model_dir).resolve() if args.model_dir else None

    for writable_dir in (data_dir, profile_dir, cache_dir, temp_dir):
        writable_dir.mkdir(parents=True, exist_ok=True)

    writable_model_cache = cache_dir / "fastembed"
    bundled_model_cache = model_dir / "fastembed" if model_dir else None
    model_cache = (
        bundled_model_cache
        if bundled_model_cache and _model_cache_ready(bundled_model_cache)
        else writable_model_cache
    )
    if _model_cache_ready(model_cache):
        os.environ["HF_HUB_OFFLINE"] = "1"

    if browser_dir:
        os.environ["PLAYWRIGHT_BROWSERS_PATH"] = str(browser_dir)
    if node_dir:
        _prepend_path(node_dir)
        os.environ["EXECJS_RUNTIME"] = "Node"

    os.environ["PYTHONUTF8"] = "1"
    os.environ["MPLCONFIGDIR"] = str(cache_dir / "matplotlib")
    os.environ["XDG_CACHE_HOME"] = str(cache_dir)
    os.environ["TEMP"] = str(temp_dir)
    os.environ["TMP"] = str(temp_dir)
    os.chdir(media_root)
    if str(media_root) not in sys.path:
        sys.path.insert(0, str(media_root))

    return {
        "media": media_root,
        "data": data_dir,
        "profiles": profile_dir,
        "cache": cache_dir,
        "model_cache": model_cache,
        "temp": temp_dir,
        "font": media_root / "docs" / "STZHONGS.TTF",
        "stop_words": media_root / "docs" / "hit_stopwords.txt",
    }


def _configure_crawler(paths: dict[str, Path]) -> None:
    import config

    config.ENABLE_CDP_MODE = False
    config.SAVE_LOGIN_STATE = True
    config.ENABLE_GET_COMMENTS = True
    # The final cross-platform analysis creates the four user-facing images.
    # Per-platform crawler clouds would duplicate work and produce extra files.
    config.ENABLE_GET_WORDCLOUD = False
    config.SAVE_DATA_OPTION = "jsonl"
    config.SAVE_DATA_PATH = str(paths["data"])
    config.USER_DATA_DIR = str(paths["profiles"] / "%s")
    config.FONT_PATH = str(paths["font"])
    config.STOP_WORDS_FILE = str(paths["stop_words"])


def _health(args: argparse.Namespace) -> int:
    paths = _prepare_runtime(args)
    _configure_crawler(paths)
    required_files = (
        paths["font"],
        paths["stop_words"],
        paths["media"] / "libs" / "douyin.js",
        paths["media"] / "libs" / "zhihu.js",
        paths["media"] / "libs" / "stealth.min.js",
    )
    missing = [str(path) for path in required_files if not path.is_file()]

    import jieba  # noqa: F401
    import pandas  # noqa: F401
    import playwright  # noqa: F401
    import snownlp  # noqa: F401
    import wordcloud  # noqa: F401
    import main as crawler_main  # noqa: F401

    semantic_model_ready = _model_cache_ready(paths["model_cache"])
    if semantic_model_ready:
        try:
            from fastembed import TextEmbedding

            model = TextEmbedding(
                model_name="BAAI/bge-small-zh-v1.5",
                cache_dir=str(paths["model_cache"]),
                threads=2,
                cuda=False,
            )
            next(model.embed(["health check"]))
        except Exception:
            semantic_model_ready = False

    payload = {
        "ready": not missing,
        "semanticModelReady": semantic_model_ready,
        "missing": missing,
    }
    print(json.dumps(payload, ensure_ascii=False))
    return 0 if not missing else 1


def _crawl(args: argparse.Namespace) -> int:
    paths = _prepare_runtime(args)
    _configure_crawler(paths)

    # MediaCrawler owns its CLI contract, so the sidecar forwards a complete,
    # deterministic argument set instead of mutating platform modules directly.
    sys.argv = [
        "crawler-backend",
        "--platform", args.platform,
        "--lt", "qrcode",
        "--type", "search",
        "--keywords", args.keywords,
        "--get_comment", "true",
        "--get_sub_comment", "false",
        "--headless", "false",
        "--save_data_option", "jsonl",
        "--save_data_path", str(paths["data"]),
        "--crawler_max_notes_count", str(args.max_notes),
        "--max_comments_count_singlenotes", str(args.max_comments),
        "--max_concurrency_num", "1",
    ]

    import main as crawler_main
    from tools.app_runner import run

    def force_stop() -> None:
        crawler = crawler_main.crawler
        cdp_manager = getattr(crawler, "cdp_manager", None) if crawler else None
        launcher = getattr(cdp_manager, "launcher", None)
        if launcher:
            launcher.cleanup()

    run(
        crawler_main.main,
        crawler_main.async_cleanup,
        cleanup_timeout_seconds=15.0,
        on_first_interrupt=force_stop,
    )
    return 0


def _analyze(args: argparse.Namespace) -> int:
    paths = _prepare_runtime(args)
    import jieba

    jieba_cache_dir = paths["cache"] / "jieba"
    jieba_cache_dir.mkdir(parents=True, exist_ok=True)
    jieba.dt.tmp_dir = str(jieba_cache_dir)

    from analyze_comments import CommentAnalyzer

    summary = CommentAnalyzer(
        data_dir=paths["data"],
        output_dir=paths["data"],
        font_path=paths["font"],
        exclude_words=args.exclude_word,
        stop_words_path=paths["stop_words"],
        model_cache_dir=paths["model_cache"],
    ).run()
    print(f"RESULT_JSON:{json.dumps(summary, ensure_ascii=False)}")
    return 0


def _parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="龙湖古寨采集工具私有后端")
    subcommands = parser.add_subparsers(dest="command", required=True)

    def add_runtime_paths(command: argparse.ArgumentParser) -> None:
        command.add_argument("--data-dir", required=True)
        command.add_argument("--profile-dir", required=True)
        command.add_argument("--cache-dir", required=True)
        command.add_argument("--temp-dir", required=True)
        command.add_argument("--browser-dir")
        command.add_argument("--node-dir")
        command.add_argument("--model-dir")

    health = subcommands.add_parser("health")
    add_runtime_paths(health)
    health.set_defaults(handler=_health)

    crawl = subcommands.add_parser("crawl")
    add_runtime_paths(crawl)
    crawl.add_argument("--platform", choices=SUPPORTED_PLATFORMS, required=True)
    crawl.add_argument("--keywords", default="龙湖古寨")
    crawl.add_argument("--max-notes", type=int, default=50)
    crawl.add_argument("--max-comments", type=int, default=50)
    crawl.set_defaults(handler=_crawl)

    analyze = subcommands.add_parser("analyze")
    add_runtime_paths(analyze)
    analyze.add_argument("--exclude-word", action="append", default=[])
    analyze.set_defaults(handler=_analyze)
    return parser


def main() -> int:
    args = _parser().parse_args()
    handler: Any = args.handler
    try:
        return int(handler(args))
    except KeyboardInterrupt:
        print("任务已停止", file=sys.stderr)
        return 130
    except Exception as error:
        print(f"运行失败: {error}", file=sys.stderr)
        traceback.print_exc(file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
