import json
from pathlib import Path

import pandas as pd
from PIL import Image

from analyze_comments import CommentAnalyzer, TopicCluster


def _comment(platform: str, content: str, sentiment: str, score: float) -> dict:
    return {
        "platform": platform,
        "content": content,
        "sentiment": sentiment,
        "sentiment_score": score,
    }


def test_generate_report_keeps_all_eight_sheets(tmp_path: Path, monkeypatch) -> None:
    data_dir = tmp_path / "data"
    data_dir.mkdir()
    monkeypatch.chdir(tmp_path)

    positive = [_comment("抖音", "古寨建筑保存完整值得参观", "好评", 0.9)]
    neutral = [_comment("抖音", "周末游客数量比较多", "中评", 0.5)]
    negative = [_comment("抖音", "停车位置较少不太方便", "差评", 0.1)]

    analyzer = CommentAnalyzer(data_dir=str(data_dir))
    analyzer.comments = [*positive, *neutral, *negative]
    analyzer.generate_report(positive, neutral, negative)

    report_path = data_dir / "龙湖古寨评论分析报告.xlsx"
    assert report_path.exists()
    assert pd.ExcelFile(report_path).sheet_names == [
        "所有评论",
        "好评",
        "中评",
        "差评",
        "统计汇总",
        "好评高频词",
        "中评高频词",
        "差评高频词",
    ]


def test_run_writes_summary_and_native_size_wordcloud(tmp_path: Path) -> None:
    data_dir = tmp_path / "data"
    comments_dir = data_dir / "douyin" / "jsonl"
    comments_dir.mkdir(parents=True)
    comments_path = comments_dir / "search_comments_2026-08-31.jsonl"
    comments = [
        {"content": "龙湖古寨建筑保存完整值得参观 😊"},
        {"content": "古寨文化底蕴深厚风景优美"},
        {"content": "周末游客数量比较多需要排队"},
    ]
    comments_path.write_text(
        "\n".join(json.dumps(comment, ensure_ascii=False) for comment in comments),
        encoding="utf-8",
    )

    analyzer = CommentAnalyzer(
        data_dir=data_dir,
        output_dir=data_dir,
        exclude_words=["龙湖古寨", "😊"],
        semantic_enabled=False,
    )
    summary = analyzer.run()

    assert summary["totalComments"] == 3
    assert "全部评论词云.png" in summary["wordclouds"]
    assert summary["excludedWords"] == ["龙湖古寨", "😊"]
    assert all("龙湖古寨" not in word for word, _ in analyzer.extract_keywords(analyzer.comments))
    assert (data_dir / "analysis-summary.json").exists()
    with Image.open(data_dir / "全部评论词云.png") as image:
        assert image.size == (1200, 800)


def test_wordcloud_uses_real_phrase_labels_not_aspect_labels(tmp_path: Path) -> None:
    analyzer = CommentAnalyzer(
        data_dir=tmp_path / "data",
        output_dir=tmp_path / "data",
        semantic_enabled=False,
    )
    comments = [
        {"content": "停车很难，车位太少"},
        {"content": "停车很难，自驾不方便"},
    ]
    topic = TopicCluster(
        aspect="交通与停车",
        label="停车难",
        variants=("停车难", "停车很难", "车位太少"),
        count=4,
    )

    frequencies = analyzer._wordcloud_frequencies(comments, [topic])

    assert "停车难" in frequencies
    assert "交通与停车" not in frequencies
    assert frequencies["停车难"] >= max(
        frequency for word, frequency in frequencies.items() if word != "停车难"
    )


def test_exclusions_preserve_other_words_and_negations(tmp_path: Path) -> None:
    analyzer = CommentAnalyzer(
        data_dir=tmp_path / "data",
        output_dir=tmp_path / "data",
        exclude_words=["😊"],
        semantic_enabled=False,
    )

    tokens = analyzer._tokens("好吃😊，停车难，不能停车")

    assert "好吃" in tokens
    assert "停车难" in tokens
    assert "不能" in tokens

    filtered_analyzer = CommentAnalyzer(
        data_dir=tmp_path / "data",
        output_dir=tmp_path / "data",
        exclude_words=["停车"],
        semantic_enabled=False,
    )
    filtered_tokens = filtered_analyzer._tokens("停车难")
    assert "停车" not in filtered_tokens


def test_phrase_mining_requires_source_contiguity_and_evaluation_signal(tmp_path: Path) -> None:
    analyzer = CommentAnalyzer(
        data_dir=tmp_path / "data",
        output_dir=tmp_path / "data",
        semantic_enabled=False,
    )
    comments = [
        {"content": "风景优美，值得再来"},
        {"content": "风景优美，值得再来"},
        {"content": "导游很容易"},
        {"content": "导游很容易"},
        {"content": "挑战小吃"},
        {"content": "挑战小吃"},
    ]

    phrases = analyzer._mine_phrase_counts(comments)

    assert "风景优美" in phrases
    assert "挑战小吃" not in phrases


def test_load_comments_deduplicates_stable_comment_ids(tmp_path: Path) -> None:
    comments_dir = tmp_path / "data" / "douyin" / "jsonl"
    comments_dir.mkdir(parents=True)
    records = [
        {"comment_id": "same", "content": "停车非常不方便"},
        {"comment_id": "same", "content": "停车非常不方便"},
        {"comment_id": "other", "content": "文化底蕴很丰富"},
    ]
    (comments_dir / "search_comments.jsonl").write_text(
        "\n".join(json.dumps(record, ensure_ascii=False) for record in records),
        encoding="utf-8",
    )
    analyzer = CommentAnalyzer(data_dir=tmp_path / "data", semantic_enabled=False)

    assert analyzer.load_comments()
    assert len(analyzer.comments) == 2
    phrases = analyzer._mine_phrase_counts(analyzer.comments * 2)
    assert "停车不方便" in phrases
    assert "文化底蕴丰富" in phrases


def test_semantic_sentiment_corrects_obvious_snownlp_error(tmp_path: Path, monkeypatch) -> None:
    analyzer = CommentAnalyzer(
        data_dir=tmp_path / "data",
        output_dir=tmp_path / "data",
        semantic_enabled=False,
    )
    analyzer.comments = [{"platform": "抖音", "content": "不好玩"}]
    monkeypatch.setattr(analyzer, "_semantic_sentiment_scores", lambda _texts: [(0.45, 0.60)])

    positive, neutral, negative = analyzer.sentiment_analysis()

    assert not positive
    assert not neutral
    assert len(negative) == 1


def test_sentiment_errors_are_counted_as_unknown(tmp_path: Path, monkeypatch) -> None:
    analyzer = CommentAnalyzer(
        data_dir=tmp_path / "data",
        output_dir=tmp_path / "data",
        semantic_enabled=False,
    )
    analyzer.comments = [{"platform": "抖音", "content": "无法分析的评论"}]
    monkeypatch.setattr(analyzer, "_sentiment_score", lambda _text: (_ for _ in ()).throw(ValueError("bad")))

    positive, neutral, negative = analyzer.sentiment_analysis()

    assert not positive
    assert not neutral
    assert not negative
    assert len(analyzer.unknown_comments) == 1
    assert analyzer._platform_stats() == [{
        "平台": "抖音",
        "好评数": 0,
        "中评数": 0,
        "差评数": 0,
        "未知数": 1,
        "总评论数": 1,
    }]
