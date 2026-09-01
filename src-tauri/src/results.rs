use std::{
    collections::HashMap,
    path::{Path, PathBuf},
};

use base64::{engine::general_purpose::STANDARD, Engine};
use serde::{Deserialize, Serialize};

#[derive(Debug, Default, Deserialize, Serialize)]
#[serde(rename_all = "camelCase")]
pub struct AnalysisSummary {
    pub total_comments: usize,
    pub positive_comments: usize,
    pub neutral_comments: usize,
    pub negative_comments: usize,
    #[serde(default)]
    pub unknown_comments: usize,
    pub wordclouds: Vec<String>,
    pub generated_at: String,
    #[serde(default)]
    pub excluded_words: Vec<String>,
    #[serde(default)]
    pub focus_keywords: HashMap<String, Vec<FocusKeyword>>,
}

#[derive(Debug, Default, Deserialize, Serialize)]
#[serde(rename_all = "camelCase")]
pub struct FocusKeyword {
    pub word: String,
    pub count: usize,
    #[serde(default)]
    pub aspect: String,
}

#[derive(Debug, Default, Deserialize, Serialize)]
#[serde(rename_all = "camelCase")]
pub struct AnalysisSettings {
    pub excluded_words: Vec<String>,
}

#[derive(Debug, Serialize)]
#[serde(rename_all = "camelCase")]
pub struct ResultImage {
    pub name: String,
    pub data_url: String,
}

#[derive(Debug, Serialize)]
#[serde(rename_all = "camelCase")]
pub struct AnalysisResults {
    pub available: bool,
    pub summary: AnalysisSummary,
    pub images: Vec<ResultImage>,
}

pub fn load(data_dir: &Path) -> Result<AnalysisResults, String> {
    let summary_path = data_dir.join("analysis-summary.json");
    if !summary_path.is_file() {
        return Ok(AnalysisResults {
            available: false,
            summary: AnalysisSummary::default(),
            images: Vec::new(),
        });
    }

    let mut summary: AnalysisSummary = serde_json::from_slice(
        &std::fs::read(&summary_path).map_err(|error| format!("读取分析摘要失败: {error}"))?,
    )
    .map_err(|error| format!("分析摘要格式错误: {error}"))?;

    let mut images = Vec::new();
    for filename in &summary.wordclouds {
        let image_path = safe_result_path(data_dir, filename)?;
        if !image_path.is_file() {
            continue;
        }
        let bytes = std::fs::read(&image_path)
            .map_err(|error| format!("读取词云图片 {} 失败: {error}", image_path.display()))?;
        images.push(ResultImage {
            name: filename.clone(),
            data_url: format!("data:image/png;base64,{}", STANDARD.encode(bytes)),
        });
    }

    if data_dir.join("analysis-settings.json").is_file() {
        let settings = load_settings(data_dir)?;
        summary.excluded_words = settings.excluded_words;
    }

    Ok(AnalysisResults {
        available: true,
        summary,
        images,
    })
}

pub fn save_settings(data_dir: &Path, excluded_words: &[String]) -> Result<(), String> {
    let settings = AnalysisSettings {
        excluded_words: excluded_words.to_vec(),
    };
    let settings_path = data_dir.join("analysis-settings.json");
    let content = serde_json::to_vec_pretty(&settings)
        .map_err(|error| format!("生成分析设置失败: {error}"))?;
    std::fs::write(&settings_path, content).map_err(|error| format!("保存分析设置失败: {error}"))
}

pub fn load_settings(data_dir: &Path) -> Result<AnalysisSettings, String> {
    let settings_path = data_dir.join("analysis-settings.json");
    if !settings_path.is_file() {
        let summary_path = data_dir.join("analysis-summary.json");
        if !summary_path.is_file() {
            return Ok(AnalysisSettings::default());
        }
        let summary: AnalysisSummary = serde_json::from_slice(
            &std::fs::read(&summary_path).map_err(|error| format!("读取分析摘要失败: {error}"))?,
        )
        .map_err(|error| format!("分析摘要格式错误: {error}"))?;
        return Ok(AnalysisSettings {
            excluded_words: summary.excluded_words,
        });
    }
    serde_json::from_slice(
        &std::fs::read(&settings_path).map_err(|error| format!("读取分析设置失败: {error}"))?,
    )
    .map_err(|error| format!("分析设置格式错误: {error}"))
}

fn safe_result_path(data_dir: &Path, filename: &str) -> Result<PathBuf, String> {
    let candidate = Path::new(filename);
    if candidate.file_name().and_then(|name| name.to_str()) != Some(filename) {
        return Err(format!("非法结果文件名: {filename}"));
    }
    Ok(data_dir.join(candidate))
}

#[cfg(test)]
mod tests {
    use std::time::{SystemTime, UNIX_EPOCH};

    use super::*;

    #[test]
    fn loads_only_summary_owned_wordclouds() {
        let unique = SystemTime::now()
            .duration_since(UNIX_EPOCH)
            .expect("system clock before unix epoch")
            .as_nanos();
        let root = std::env::temp_dir().join(format!("longhuguzhai-results-{unique}"));
        std::fs::create_dir_all(&root).expect("create result fixture directory");
        std::fs::write(root.join("全部评论词云.png"), b"png").expect("write image fixture");
        let summary = r#"{
                "totalComments": 3,
                "positiveComments": 1,
                "neutralComments": 1,
                "negativeComments": 1,
                "wordclouds": ["全部评论词云.png"],
                "generatedAt": "2026-08-31T00:00:00Z"
            }"#;
        std::fs::write(root.join("analysis-summary.json"), summary.as_bytes())
            .expect("write summary fixture");

        let result = load(&root).expect("load analysis result");

        assert!(result.available);
        assert_eq!(result.summary.total_comments, 3);
        assert_eq!(result.images.len(), 1);
        assert_eq!(result.images[0].name, "全部评论词云.png");
        assert!(result.images[0]
            .data_url
            .starts_with("data:image/png;base64,"));

        std::fs::remove_dir_all(&root).expect("remove result fixture directory");
    }

    #[test]
    fn rejects_paths_outside_the_result_directory() {
        let error = safe_result_path(Path::new("data"), "../secret.png")
            .expect_err("path traversal must be rejected");
        assert!(error.contains("非法结果文件名"));
    }

    #[test]
    fn persists_excluded_words_for_the_next_results_load() {
        let unique = SystemTime::now()
            .duration_since(UNIX_EPOCH)
            .expect("system clock before unix epoch")
            .as_nanos();
        let root = std::env::temp_dir().join(format!("longhuguzhai-settings-{unique}"));
        std::fs::create_dir_all(&root).expect("create settings fixture directory");
        let words = vec!["😊".to_string(), "停车难".to_string()];

        save_settings(&root, &words).expect("save analysis settings");
        let settings = load_settings(&root).expect("load analysis settings");

        assert_eq!(settings.excluded_words, words);
        std::fs::remove_file(root.join("analysis-settings.json")).expect("remove settings fixture");
        std::fs::remove_dir(&root).expect("remove settings fixture directory");
    }
}
