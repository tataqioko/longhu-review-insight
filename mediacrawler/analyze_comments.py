#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""龙湖古寨评论分析、词云和报表生成入口。"""

from __future__ import annotations

import argparse
import json
import math
import os
import re
from collections import Counter
from datetime import datetime, timezone
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Iterable

import jieba
import jieba.posseg
import pandas as pd
from snownlp import SnowNLP
from wordcloud import WordCloud


STOP_WORDS = {
    "的", "了", "是", "在", "我", "有", "和", "就", "不", "人", "都", "一",
    "一个", "上", "也", "很", "到", "说", "要", "去", "你", "会", "着",
    "看", "好", "自己", "这", "吗", "个", "来", "里", "下", "真", "时候", "过",
    "什么", "啊", "哦", "哈", "嗯", "吧", "呢", "么", "呀", "额", "嘛",
    # The search subject is context, not a useful differentiator between
    # advantages and complaints in this dedicated Longhu Ancient Village app.
    "龙湖", "古寨", "龙湖古寨", "潮汕", "潮州", "潮州古城", "潮汕人", "潮州人",
    "地方", "里面", "我们", "可以", "就是", "这个", "还有", "现在", "一下",
    "一定", "怎么", "那个", "作为", "去过", "视频", "感觉", "听说",
    "一次", "进去", "上桌", "女人",
}

CONTENT_POS_TAGS = {"n", "nr", "ns", "nt", "nz", "v", "vd", "vn", "a", "an", "ad", "l", "i"}
EVALUATION_POS_TAGS = {"a", "ad", "l", "i"}
NEGATION_WORDS = {"不", "不是", "没有", "不能", "不要", "不太", "不够", "无法", "难以"}
DEGREE_POS_TAGS = {"d", "df", "zg"}
SEGMENT_SPLITTER = re.compile(r"[，。！？；：,.!?;:\n]+")
MIN_PHRASE_COUNT = 1
MAX_CANDIDATE_PHRASES = 320
PHRASE_MAX_LENGTH = 10
ASPECT_DEFINITIONS = (
    ("环境与景色", "景区环境卫生、景色风光和拍照观感的评价", 0.55),
    ("历史文化与建筑", "历史文化、传统建筑和人文底蕴的评价", 0.55),
    ("餐饮与小吃", "景区小吃是否好吃、餐饮口味和食品品质的评价", 0.50),
    ("交通与停车", "交通便利程度、停车位置和停车难度的评价", 0.55),
    ("门票与价格", "门票、收费、商品价格和性价比的评价", 0.50),
    ("服务与管理", "工作人员、导游讲解和管理服务的评价", 0.50),
    ("拥挤与排队", "游客数量、拥挤程度和排队时间的评价", 0.55),
    ("游览体验", "景区是否值得游玩、体验有趣或无聊的评价", 0.55),
)
EVALUATION_ANCHOR = "游客对景区体验的具体优点或缺点"
NON_EVALUATION_ANCHORS = (
    "人物或地点名称",
    "历史知识或故事叙述",
    "无实际评价的网络套话",
)
SENTIMENT_ANCHORS = (
    "游客明确称赞景区，体验很好，值得游览",
    "游客明确批评景区，体验很差，不值得游览",
)
QUESTION_PATTERN = re.compile(r"(?:[?？]|吗|么|多少|怎么|如何)\s*$")


@dataclass(frozen=True)
class TopicCluster:
    """A group of corpus-derived phrases represented by one real phrase."""

    aspect: str
    label: str
    variants: tuple[str, ...]
    count: int

PLATFORMS = {
    "xhs": "小红书",
    "dy": "抖音",
    "douyin": "抖音",
    "ks": "快手",
    "kuaishou": "快手",
    "bili": "B站",
    "bilibili": "B站",
    "wb": "微博",
    "weibo": "微博",
    "tieba": "贴吧",
    "zhihu": "知乎",
}


class CommentAnalyzer:
    """Loads crawler output and writes all analysis artifacts into one directory."""

    def __init__(
        self,
        data_dir: str | os.PathLike[str] = "data",
        output_dir: str | os.PathLike[str] | None = None,
        font_path: str | os.PathLike[str] | None = None,
        exclude_words: Iterable[str] | None = None,
        stop_words_path: str | os.PathLike[str] | None = None,
        model_cache_dir: str | os.PathLike[str] | None = None,
        semantic_enabled: bool = True,
    ) -> None:
        self.data_dir = Path(data_dir).resolve()
        self.output_dir = Path(output_dir or data_dir).resolve()
        self.font_path = self._resolve_font_path(font_path)
        self.exclude_words = tuple(dict.fromkeys(
            word.strip() for word in (exclude_words or ()) if word.strip()
        ))
        self.excluded_tokens = frozenset(
            word for word in self.exclude_words if re.search(r"[\u4e00-\u9fffA-Za-z0-9]", word)
        )
        self.inline_exclusions = tuple(
            word for word in self.exclude_words if word not in self.excluded_tokens
        )
        for word in self.excluded_tokens:
            jieba.add_word(word)
        self.stop_words = self._load_stop_words(stop_words_path)
        self.model_cache_dir = Path(model_cache_dir).resolve() if model_cache_dir else None
        self.semantic_enabled = semantic_enabled
        self._embedding_model: Any = None
        self.comments: list[dict[str, Any]] = []
        self.unknown_comments: list[dict[str, Any]] = []

    def _load_stop_words(self, stop_words_path: str | os.PathLike[str] | None) -> set[str]:
        stop_words = set(STOP_WORDS)
        candidates = [
            Path(stop_words_path).resolve() if stop_words_path else None,
            Path(__file__).resolve().parent / "docs" / "hit_stopwords.txt",
        ]
        for candidate in candidates:
            if not candidate or not candidate.is_file():
                continue
            stop_words.update(
                line.strip() for line in candidate.read_text(encoding="utf-8").splitlines()
                if line.strip()
            )
            break
        return stop_words

    def _resolve_font_path(self, font_path: str | os.PathLike[str] | None) -> Path:
        candidates = [
            Path(font_path).resolve() if font_path else None,
            Path(__file__).resolve().parent / "docs" / "STZHONGS.TTF",
            Path("C:/Windows/Fonts/msyh.ttc"),
            Path("C:/Windows/Fonts/simhei.ttf"),
            Path("C:/Windows/Fonts/simsun.ttc"),
        ]
        for candidate in candidates:
            if candidate and candidate.is_file():
                return candidate
        raise FileNotFoundError("未找到可用于中文词云的字体文件")

    def load_comments(self) -> bool:
        """Loads comment records from each platform's JSON or JSONL output."""
        print("正在加载评论数据...")
        self.comments.clear()
        seen_record_ids: set[tuple[str, str]] = set()
        seen_long_content: set[tuple[str, str]] = set()

        for platform_id, platform_name in PLATFORMS.items():
            platform_dir = self.data_dir / platform_id
            if not platform_dir.is_dir():
                continue

            comment_files = sorted({
                *platform_dir.glob("*comments*.json"),
                *platform_dir.glob("*comments*.jsonl"),
                *(platform_dir / "json").glob("*comments*.json"),
                *(platform_dir / "jsonl").glob("*comments*.jsonl"),
            })

            loaded_count = 0
            for comment_file in comment_files:
                for record in self._read_records(comment_file):
                    content = self._content_from(record)
                    if len(content) <= 5:
                        continue
                    record_id = self._record_id(record)
                    deduplication_key = (platform_name, record_id) if record_id else None
                    if deduplication_key and deduplication_key in seen_record_ids:
                        continue
                    if deduplication_key:
                        seen_record_ids.add(deduplication_key)
                    normalized_content = re.sub(r"\s+", "", content)
                    content_key = (platform_name, normalized_content)
                    if len(normalized_content) >= 12 and content_key in seen_long_content:
                        continue
                    if len(normalized_content) >= 12:
                        seen_long_content.add(content_key)
                    self.comments.append({
                        "platform": platform_name,
                        "content": content,
                        "raw_data": record,
                    })
                    loaded_count += 1

            if loaded_count:
                print(f"  [成功] {platform_name}: {loaded_count} 条评论")

        print(f"\n总计加载 {len(self.comments)} 条评论\n")
        return bool(self.comments)

    def _read_records(self, path: Path) -> list[dict[str, Any]]:
        try:
            if path.suffix == ".jsonl":
                records: list[dict[str, Any]] = []
                with path.open("r", encoding="utf-8") as file:
                    for line in file:
                        try:
                            record = json.loads(line)
                        except json.JSONDecodeError:
                            continue
                        if isinstance(record, dict):
                            records.append(record)
                return records

            payload = json.loads(path.read_text(encoding="utf-8"))
            if isinstance(payload, dict):
                return [payload]
            if isinstance(payload, list):
                return [record for record in payload if isinstance(record, dict)]
        except (OSError, json.JSONDecodeError) as error:
            print(f"  [错误] 读取文件 {path.name} 失败: {error}")
        return []

    @staticmethod
    def _content_from(record: dict[str, Any]) -> str:
        for field in ("content", "note_content", "comment_content", "comment_text", "text"):
            value = record.get(field)
            if isinstance(value, str) and value.strip():
                return value.strip()
        return ""

    @staticmethod
    def _record_id(record: dict[str, Any]) -> str:
        for field in ("comment_id", "commentId", "id"):
            value = record.get(field)
            if value is not None and str(value).strip():
                return str(value).strip()
        return ""

    def sentiment_analysis(
        self,
    ) -> tuple[list[dict[str, Any]], list[dict[str, Any]], list[dict[str, Any]]]:
        """Classifies comments into positive, neutral, and negative groups."""
        print("正在进行情感分析...")
        grouped: dict[str, list[dict[str, Any]]] = {"好评": [], "中评": [], "差评": []}
        self.unknown_comments.clear()
        contents = [str(comment["content"]) for comment in self.comments]
        comment_clauses = [
            [clause.strip() for clause in SEGMENT_SPLITTER.split(content) if clause.strip()]
            for content in contents
        ]
        semantic_scores = self._semantic_sentiment_scores(contents)
        flat_clauses = [clause for clauses in comment_clauses for clause in clauses]
        clause_semantic_scores = self._semantic_sentiment_scores(flat_clauses)
        clause_offset = 0

        for index, comment in enumerate(self.comments):
            clauses = comment_clauses[index]
            clause_scores = clause_semantic_scores[clause_offset:clause_offset + len(clauses)]
            clause_offset += len(clauses)
            try:
                content = contents[index]
                semantic_pair = semantic_scores[index] if semantic_scores else None
                score = self._corrected_sentiment_score(content, semantic_pair)
            except Exception as error:
                comment["sentiment"] = "未知"
                comment["sentiment_error"] = str(error)
                self.unknown_comments.append(comment)
                continue

            sentiment = self._sentiment_label(score)

            matching_clauses = [
                clause
                for clause_index, clause in enumerate(clauses)
                if self._sentiment_label(self._corrected_sentiment_score(
                    clause,
                    clause_scores[clause_index] if clause_scores else None,
                    preserve_mixed=False,
                )) == sentiment
            ]

            comment["sentiment"] = sentiment
            comment["sentiment_score"] = score
            comment["analysis_content"] = "。".join(matching_clauses) if matching_clauses else content
            grouped[sentiment].append(comment)

        for sentiment in ("好评", "中评", "差评"):
            print(f"  {sentiment}: {len(grouped[sentiment])} 条")
        print()
        return grouped["好评"], grouped["中评"], grouped["差评"]

    @staticmethod
    def _sentiment_label(score: float) -> str:
        if score > 0.65:
            return "好评"
        if score < 0.35:
            return "差评"
        return "中评"

    def _corrected_sentiment_score(
        self,
        text: str,
        semantic_pair: tuple[float, float] | None,
        *,
        preserve_mixed: bool = True,
    ) -> float:
        score = self._sentiment_score(text)
        if QUESTION_PATTERN.search(text):
            return 0.5
        nonempty_clauses = [clause for clause in SEGMENT_SPLITTER.split(text) if clause.strip()]
        if preserve_mixed and score == 0.5 and len(nonempty_clauses) > 1:
            return score
        if semantic_pair:
            positive_similarity, negative_similarity = semantic_pair
            difference = positive_similarity - negative_similarity
            if abs(difference) >= 0.03:
                return max(0.0, min(1.0, 0.5 + difference * 4.0))
        return score

    def _semantic_sentiment_scores(self, texts: list[str]) -> list[tuple[float, float]]:
        model = self._embedding()
        if model is None or not texts:
            return []

        vectors = list(model.embed([*SENTIMENT_ANCHORS, *texts], batch_size=64))
        positive_anchor, negative_anchor = vectors[:2]
        return [
            (
                self._cosine_similarity(vector, positive_anchor),
                self._cosine_similarity(vector, negative_anchor),
            )
            for vector in vectors[2:]
        ]

    @staticmethod
    def _sentiment_score(text: str) -> float:
        clauses = [clause.strip() for clause in SEGMENT_SPLITTER.split(text) if clause.strip()]
        base_score = float(SnowNLP(text).sentiments)
        if len(clauses) < 2:
            return base_score

        clause_scores = [float(SnowNLP(clause).sentiments) for clause in clauses]
        # A comment containing clearly positive and negative clauses is a
        # mixed review; keeping it near the neutral boundary is more useful
        # than letting one clause decide the entire comment.
        has_positive = any(score > 0.65 for score in clause_scores)
        has_negative = any(score < 0.35 for score in clause_scores)
        if has_positive and has_negative and max(clause_scores) - min(clause_scores) >= 0.3:
            return 0.5
        return base_score

    def _keyword_counts(self, comments: list[dict[str, Any]]) -> Counter[str]:
        return Counter(token for comment in comments for token in self._tokens(self._analysis_content(comment)))

    @staticmethod
    def _analysis_content(comment: dict[str, Any]) -> str:
        return str(comment.get("analysis_content") or comment["content"])

    def _tokens(self, text: str, extra_tokens: Iterable[str] = ()) -> list[str]:
        return [
            token
            for segment in self._token_segments(text, extra_tokens)
            for token in segment
        ]

    def _token_segments(self, text: str, extra_tokens: Iterable[str] = ()) -> list[list[str]]:
        text = self._remove_inline_exclusions(text)

        extra_token_set = set(extra_tokens)
        segments: list[list[str]] = []
        for segment in SEGMENT_SPLITTER.split(text):
            tokens: list[str] = []
            for token, flag in self._tagged_segment(segment):
                token = token.strip()
                if (
                    len(token) > 1
                    and token not in self.excluded_tokens
                    and (token not in self.stop_words or token in NEGATION_WORDS)
                    and (
                        flag.split("_")[0] in CONTENT_POS_TAGS
                        or token in NEGATION_WORDS
                        or token in extra_token_set
                    )
                    and not self._is_repeated_token(token)
                ):
                    tokens.append(token)
            if tokens:
                segments.append(tokens)
        return segments

    def _remove_inline_exclusions(self, text: str) -> str:
        for excluded_word in self.inline_exclusions:
            text = text.replace(excluded_word, "")
        return text

    @staticmethod
    def _tagged_segment(segment: str) -> list[tuple[str, str]]:
        tagged = []
        for token, flag in jieba.posseg.cut(segment):
            token = token.strip()
            base_flag = flag.split("_")[0]
            if token and not CommentAnalyzer._is_repeated_token(token):
                tagged.append((token, base_flag))
        return tagged

    @staticmethod
    def _is_repeated_token(token: str) -> bool:
        if len(token) % 2:
            return False
        midpoint = len(token) // 2
        return token[:midpoint] == token[midpoint:]

    def _mine_phrase_counts(self, comments: list[dict[str, Any]]) -> Counter[str]:
        phrase_counts: Counter[str] = Counter()
        token_document_counts: Counter[str] = Counter()
        phrase_parts: dict[str, tuple[str, ...]] = {}
        for comment in comments:
            document_phrases: set[str] = set()
            text = self._remove_inline_exclusions(self._analysis_content(comment))
            for segment in SEGMENT_SPLITTER.split(text):
                eligible_run: list[tuple[str, str]] = []

                def flush_run() -> None:
                    if not eligible_run:
                        return
                    for token, _ in eligible_run:
                        if len(token) >= 2:
                            token_document_counts[token] += 1

                    # Keep only source-contiguous adjective/verb-bearing phrases.
                    # Pure noun sequences remain available as ordinary keywords;
                    # they are not strong enough to be presented as evaluations.
                    for size in (1, 2, 3):
                        for index in range(len(eligible_run) - size + 1):
                            phrase_tokens = eligible_run[index:index + size]
                            phrase = "".join(token for token, _ in phrase_tokens)
                            flags = [flag for _, flag in phrase_tokens]
                            if (
                                3 <= len(phrase) <= PHRASE_MAX_LENGTH
                                and (size == 1 or len(set(token for token, _ in phrase_tokens)) > 1)
                                and self._is_evaluation_phrase(phrase, flags)
                            ):
                                document_phrases.add(phrase)
                                phrase_parts.setdefault(phrase, tuple(token for token, _ in phrase_tokens))
                    eligible_run.clear()

                for token, flag in self._tagged_segment(segment):
                    eligible = (
                        token not in self.excluded_tokens
                        and (token not in self.stop_words or token in NEGATION_WORDS)
                        and (flag in CONTENT_POS_TAGS or token in NEGATION_WORDS)
                    )
                    if eligible:
                        eligible_run.append((token, flag))
                    elif flag in DEGREE_POS_TAGS:
                        continue
                    else:
                        flush_run()
                flush_run()
            phrase_counts.update(document_phrases)

        scored = {}
        for phrase, count in phrase_counts.items():
            tokens = phrase_parts.get(phrase, ())
            if not tokens:
                continue
            cohesion = min(
                count / max(token_document_counts[token], 1)
                for token in tokens
            )
            # A phrase must recur as a unit more often than chance would
            # predict from its component words. This suppresses fragments such
            # as "导游容易" while retaining expressions like "文化底蕴丰富".
            if cohesion >= 0.04:
                scored[phrase] = count * (1.0 + cohesion)
        return Counter({
            phrase: phrase_counts[phrase]
            for phrase, _ in sorted(scored.items(), key=lambda item: (item[1], len(item[0])), reverse=True)
            if phrase_counts[phrase] >= MIN_PHRASE_COUNT
        })

    @staticmethod
    def _is_evaluation_phrase(phrase: str, flags: list[str]) -> bool:
        if flags[-1] in EVALUATION_POS_TAGS:
            return True

        reparsed = [flag.split("_")[0] for _, flag in jieba.posseg.cut(phrase)]
        if len(reparsed) == 1 and reparsed[0] in EVALUATION_POS_TAGS:
            return True

        if flags[-1] in {"v", "vn", "nr"}:
            score = float(SnowNLP(phrase).sentiments)
            return score <= 0.3 or score >= 0.7
        return False

    def _embedding(self) -> Any | None:
        if not self.semantic_enabled:
            return None
        if self._embedding_model is None:
            try:
                from fastembed import TextEmbedding

                self._embedding_model = TextEmbedding(
                    model_name="BAAI/bge-small-zh-v1.5",
                    cache_dir=str(self.model_cache_dir) if self.model_cache_dir else None,
                    threads=2,
                    cuda=False,
                )
            except Exception as error:
                print(f"  [提示] 中文语义模型不可用，将使用统计短语: {error}")
                self.semantic_enabled = False
                return None
        return self._embedding_model

    @staticmethod
    def _cosine_similarity(left: Any, right: Any) -> float:
        dot = sum(float(a) * float(b) for a, b in zip(left, right))
        left_norm = math.sqrt(sum(float(value) ** 2 for value in left))
        right_norm = math.sqrt(sum(float(value) ** 2 for value in right))
        return dot / (left_norm * right_norm) if left_norm and right_norm else 0.0

    def _topics_for(
        self,
        comments: list[dict[str, Any]],
        expected_sentiment: str | None = None,
    ) -> list[TopicCluster]:
        counts = self._mine_phrase_counts(comments)
        phrases = [
            phrase for phrase, count in counts.most_common()
            if count >= MIN_PHRASE_COUNT
        ]
        phrases = phrases[:MAX_CANDIDATE_PHRASES]
        model = self._embedding()
        if model is None:
            return []

        aspect_labels = [label for label, _, _ in ASPECT_DEFINITIONS]
        aspect_queries = [query for _, query, _ in ASPECT_DEFINITIONS]
        quality_anchors = [EVALUATION_ANCHOR, *NON_EVALUATION_ANCHORS]
        labels_and_phrases = [*aspect_queries, *quality_anchors, *SENTIMENT_ANCHORS, *phrases]
        vectors = list(model.embed(labels_and_phrases, batch_size=64))
        label_vectors = vectors[:len(ASPECT_DEFINITIONS)]
        anchor_start = len(ASPECT_DEFINITIONS)
        quality_vectors = vectors[anchor_start:anchor_start + len(quality_anchors)]
        sentiment_start = anchor_start + len(quality_anchors)
        positive_vector, negative_vector = vectors[sentiment_start:sentiment_start + 2]
        phrase_vectors = vectors[sentiment_start + 2:]
        candidates: list[tuple[float, str, int, str, Any]] = []
        for phrase, vector in zip(phrases, phrase_vectors):
            scores = [self._cosine_similarity(vector, label_vector) for label_vector in label_vectors]
            best_index = max(range(len(scores)), key=scores.__getitem__)
            best_score = scores[best_index]
            minimum_aspect_score = ASPECT_DEFINITIONS[best_index][2]
            evaluation_score = self._cosine_similarity(vector, quality_vectors[0])
            noise_score = max(
                self._cosine_similarity(vector, anchor_vector)
                for anchor_vector in quality_vectors[1:]
            )
            positive_score = self._cosine_similarity(vector, positive_vector)
            negative_score = self._cosine_similarity(vector, negative_vector)
            sentiment_matches = (
                expected_sentiment is None
                or expected_sentiment == "好评" and positive_score - negative_score >= 0.02
                or expected_sentiment == "差评" and negative_score - positive_score >= 0.02
                or expected_sentiment == "中评" and counts[phrase] >= 2
            )
            if (
                best_score >= minimum_aspect_score
                and evaluation_score >= 0.34
                and noise_score - evaluation_score < 0.08
                and sentiment_matches
            ):
                candidates.append((
                    counts[phrase] * best_score * evaluation_score,
                    phrase,
                    counts[phrase],
                    aspect_labels[best_index],
                    vector,
                ))

        clusters: list[dict[str, Any]] = []
        for score, phrase, count, aspect, vector in sorted(candidates, reverse=True, key=lambda item: item[0]):
            matching_cluster = next(
                (
                    cluster for cluster in clusters
                    if cluster["aspect"] == aspect
                    and self._cosine_similarity(vector, cluster["vector"]) >= 0.88
                ),
                None,
            )
            if matching_cluster:
                matching_cluster["variants"].append(phrase)
                matching_cluster["count"] += count
                matching_cluster["score"] += score
                continue
            clusters.append({
                "aspect": aspect,
                "label": phrase,
                "variants": [phrase],
                "count": count,
                "score": score,
                "vector": vector,
            })

        selected: list[TopicCluster] = []
        aspect_counts: Counter[str] = Counter()
        for cluster in sorted(clusters, key=lambda item: item["score"], reverse=True):
            aspect = str(cluster["aspect"])
            if aspect_counts[aspect] >= 1:
                continue
            selected.append(TopicCluster(
                aspect=aspect,
                label=str(cluster["label"]),
                variants=tuple(cluster["variants"][:6]),
                count=int(cluster["count"]),
            ))
            aspect_counts[aspect] += 1
            if len(selected) >= 12:
                break
        return selected

    def extract_keywords(
        self,
        comments: list[dict[str, Any]],
        top_n: int = 20,
    ) -> list[tuple[str, int]]:
        counts = self._keyword_counts(comments)
        return counts.most_common(top_n)

    def _wordcloud_frequencies(
        self,
        comments: list[dict[str, Any]],
        topics: Iterable[TopicCluster],
    ) -> dict[str, float]:
        topics = tuple(topics)
        topic_labels = {topic.label for topic in topics}
        prepared_text = " ".join(self._analysis_content(comment) for comment in comments)
        prepared_text = self._remove_inline_exclusions(prepared_text)
        for topic in topics:
            jieba.add_word(topic.label)
            for variant in sorted(topic.variants, key=len, reverse=True):
                if variant != topic.label:
                    # Merge synonyms into a representative phrase from the
                    # source comments; aspect labels remain metadata only.
                    prepared_text = prepared_text.replace(variant, f" {topic.label} ")

        counts = Counter(
            token
            for segment in SEGMENT_SPLITTER.split(prepared_text)
            for token in self._tokens(segment, topic_labels)
        )
        frequencies = {word: float(count) for word, count in counts.items()}
        ordinary_peak = max(
            (count for word, count in counts.items() if word not in topic_labels),
            default=1,
        )
        for rank, topic in enumerate(topics):
            if topic.label not in frequencies:
                continue
            # Focus phrases are still corpus-derived; the floor only controls
            # visual hierarchy and does not change the raw count shown in UI.
            prominence = max(0.72, 1.35 - rank * 0.15)
            frequencies[topic.label] = max(
                frequencies[topic.label] * 2.6,
                ordinary_peak * prominence,
            )
        return frequencies

    def generate_wordcloud(
        self,
        comments: list[dict[str, Any]],
        title: str,
        filename: str,
        topics: Iterable[TopicCluster] = (),
    ) -> Path | None:
        """Generates one word cloud and propagates generation failures."""
        if not comments:
            print(f"  [跳过] {title} - 没有符合条件的评论")
            return None

        frequencies = self._wordcloud_frequencies(comments, topics)
        if not frequencies:
            print(f"  [跳过] {title} - 没有可用关键词")
            return None

        output_path = self.output_dir / filename
        output_path.parent.mkdir(parents=True, exist_ok=True)
        print(f"  生成 {title}...")

        try:
            wordcloud = WordCloud(
                width=1200,
                height=800,
                background_color="white",
                font_path=str(self.font_path),
                max_words=100,
                relative_scaling=0.5,
                colormap="viridis",
            ).generate_from_frequencies(frequencies)

            wordcloud.to_file(str(output_path))
        except Exception as error:
            raise RuntimeError(f"生成 {title} 失败: {error}") from error

        print(f"    已保存: {output_path}")
        return output_path

    def generate_report(
        self,
        positive_comments: list[dict[str, Any]],
        neutral_comments: list[dict[str, Any]],
        negative_comments: list[dict[str, Any]],
        topic_groups: dict[str, list[TopicCluster]] | None = None,
    ) -> Path:
        """Writes the eight-sheet Excel workbook and matching text report."""
        self.output_dir.mkdir(parents=True, exist_ok=True)
        output_file = self.output_dir / "龙湖古寨评论分析报告.xlsx"
        grouped = {
            "好评": positive_comments,
            "中评": neutral_comments,
            "差评": negative_comments,
        }
        keyword_groups = {
            sentiment: self.extract_keywords(comments, 30)
            for sentiment, comments in grouped.items()
        }
        print("\n生成 Excel 报告...")
        with pd.ExcelWriter(output_file, engine="openpyxl") as writer:
            self._comment_frame(self.comments, include_sentiment=True).to_excel(
                writer,
                sheet_name="所有评论",
                index=False,
            )
            for sentiment, comments in grouped.items():
                self._comment_frame(comments).to_excel(writer, sheet_name=sentiment, index=False)

            platform_stats = self._platform_stats()
            pd.DataFrame(platform_stats).to_excel(writer, sheet_name="统计汇总", index=False)

            for sentiment, keywords in keyword_groups.items():
                pd.DataFrame(keywords, columns=["关键词", "出现次数"]).to_excel(
                    writer,
                    sheet_name=f"{sentiment}高频词",
                    index=False,
                )

        self._write_text_report(
            grouped,
            keyword_groups,
            topic_groups or {},
            platform_stats,
        )
        print(f"  Excel 报告已保存: {output_file}\n")
        return output_file

    @staticmethod
    def _comment_frame(
        comments: list[dict[str, Any]],
        *,
        include_sentiment: bool = False,
    ) -> pd.DataFrame:
        rows = []
        for comment in comments:
            row = {
                "平台": comment["platform"],
                "评论内容": comment["content"],
                "情感得分": round(float(comment.get("sentiment_score", 0)), 3),
            }
            if include_sentiment:
                row["情感分类"] = comment.get("sentiment", "未知")
            rows.append(row)

        columns = ["平台", "评论内容"]
        if include_sentiment:
            columns.append("情感分类")
        columns.append("情感得分")
        return pd.DataFrame(rows, columns=columns)

    def _platform_stats(self) -> list[dict[str, int | str]]:
        counts: dict[str, dict[str, int]] = {}
        for comment in self.comments:
            platform = str(comment["platform"])
            sentiment = str(comment.get("sentiment", "未知"))
            platform_counts = counts.setdefault(
                platform,
                {"好评": 0, "中评": 0, "差评": 0, "未知": 0},
            )
            if sentiment in platform_counts:
                platform_counts[sentiment] += 1

        return [
            {
                "平台": platform,
                "好评数": values["好评"],
                "中评数": values["中评"],
                "差评数": values["差评"],
                "未知数": values["未知"],
                "总评论数": sum(values.values()),
            }
            for platform, values in sorted(counts.items())
        ]

    def _write_text_report(
        self,
        grouped: dict[str, list[dict[str, Any]]],
        keyword_groups: dict[str, list[tuple[str, int]]],
        topic_groups: dict[str, list[TopicCluster]],
        platform_stats: list[dict[str, int | str]],
    ) -> None:
        total = len(self.comments)
        lines = [
            "龙湖古寨评论数据分析报告",
            "=" * 32,
            "",
            f"总评论数: {total} 条",
        ]
        for sentiment in ("好评", "中评", "差评"):
            count = len(grouped[sentiment])
            percentage = count / total * 100 if total else 0
            lines.append(f"{sentiment}数: {count} 条 ({percentage:.1f}%)")

        lines.extend(["", "平台分布:"])
        for stats in platform_stats:
            lines.append(
                f"{stats['平台']}: {stats['总评论数']} 条 "
                f"(好评 {stats['好评数']}, 中评 {stats['中评数']}, 差评 {stats['差评数']}, "
                f"未知 {stats['未知数']})"
            )

        for sentiment in ("好评", "中评", "差评"):
            lines.extend(["", f"{sentiment}高频词 TOP 10:"])
            lines.extend(
                f"{index}. {word} ({count}次)"
                for index, (word, count) in enumerate(keyword_groups[sentiment][:10], 1)
            )
            lines.extend([f"{sentiment}重点主题:"])
            lines.extend(
                f"- {topic.aspect}: {topic.label} ({topic.count}次)"
                for topic in topic_groups.get(sentiment, [])
            )
        if self.unknown_comments:
            lines.extend([
                "",
                f"未知情感: {len(self.unknown_comments)} 条（原评论保留在报表中）",
            ])

        (self.output_dir / "统计报告.txt").write_text("\n".join(lines) + "\n", encoding="utf-8")

    def run(self) -> dict[str, Any]:
        """Runs analysis and returns the same summary persisted for the Tauri UI."""
        if not self.load_comments():
            raise RuntimeError("未找到评论数据，请先采集评论")

        positive, neutral, negative = self.sentiment_analysis()
        grouped = {"好评": positive, "中评": neutral, "差评": negative}
        topic_groups = {
            sentiment: self._topics_for(comments, sentiment)
            for sentiment, comments in grouped.items()
        }
        generated_images = []
        for comments, title, filename, topics in (
            (positive, "龙湖古寨 - 好评词云", "好评词云.png", topic_groups["好评"]),
            (neutral, "龙湖古寨 - 中评词云", "中评词云.png", topic_groups["中评"]),
            (negative, "龙湖古寨 - 差评词云", "差评词云.png", topic_groups["差评"]),
            (self.comments, "龙湖古寨 - 全部评论词云", "全部评论词云.png", self._topics_for(self.comments)),
        ):
            generated = self.generate_wordcloud(comments, title, filename, topics)
            if generated:
                generated_images.append(generated.name)

        self.generate_report(positive, neutral, negative, topic_groups)
        summary = {
            "totalComments": len(self.comments),
            "positiveComments": len(positive),
            "neutralComments": len(neutral),
            "negativeComments": len(negative),
            "unknownComments": len(self.unknown_comments),
            "wordclouds": generated_images,
            "generatedAt": datetime.now(timezone.utc).isoformat(),
            "excludedWords": list(self.exclude_words),
            "focusKeywords": {
                sentiment: [
                    {"word": topic.label, "count": topic.count, "aspect": topic.aspect}
                    for topic in topic_groups[sentiment]
                ]
                for sentiment in grouped
            },
        }
        (self.output_dir / "analysis-summary.json").write_text(
            json.dumps(summary, ensure_ascii=False, indent=2),
            encoding="utf-8",
        )
        return summary


def main() -> int:
    parser = argparse.ArgumentParser(description="分析 MediaCrawler 评论数据")
    parser.add_argument("--data-dir", default="data")
    parser.add_argument("--output-dir")
    parser.add_argument("--font-path")
    parser.add_argument("--exclude-word", action="append", default=[])
    args = parser.parse_args()

    analyzer = CommentAnalyzer(
        data_dir=args.data_dir,
        output_dir=args.output_dir,
        font_path=args.font_path,
        exclude_words=args.exclude_word,
    )
    summary = analyzer.run()
    print(json.dumps(summary, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
