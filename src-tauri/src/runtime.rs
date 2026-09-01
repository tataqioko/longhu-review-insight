use std::{
    fs::OpenOptions,
    io::{BufRead, BufReader, Write},
    path::{Path, PathBuf},
    process::{Command, Stdio},
    sync::{
        atomic::{AtomicBool, Ordering},
        Arc, Mutex,
    },
};

use serde::{Deserialize, Serialize};
use tauri::{AppHandle, Emitter, Manager};

use crate::results;

const CREATE_NO_WINDOW: u32 = 0x0800_0000;

#[derive(Debug, Clone)]
pub struct AppPaths {
    pub data_dir: PathBuf,
    pub profile_dir: PathBuf,
    pub log_dir: PathBuf,
    pub cache_dir: PathBuf,
    pub temp_dir: PathBuf,
    pub backend: Backend,
    pub browser_dir: Option<PathBuf>,
    pub node_dir: Option<PathBuf>,
    pub model_dir: Option<PathBuf>,
}

#[derive(Debug, Clone)]
pub enum Backend {
    Bundled(PathBuf),
    Development {
        script: PathBuf,
        media_root: PathBuf,
    },
}

#[derive(Debug, Serialize)]
#[serde(rename_all = "camelCase")]
pub struct RuntimeStatus {
    pub ready: bool,
    pub backend_ready: bool,
    pub browser_ready: bool,
    pub node_ready: bool,
    pub semantic_model_ready: bool,
    pub bundled: bool,
    pub data_dir: String,
    pub message: String,
}

#[derive(Debug, Clone, Serialize)]
#[serde(rename_all = "camelCase")]
pub struct RuntimeEventPayload {
    pub kind: &'static str,
    pub level: &'static str,
    pub message: String,
    pub platform: Option<String>,
    pub progress: Option<u8>,
}

#[derive(Debug, Deserialize)]
#[serde(rename_all = "camelCase")]
struct HealthPayload {
    ready: bool,
    semantic_model_ready: bool,
}

#[derive(Default)]
pub struct RuntimeState {
    running: AtomicBool,
    cancelled: AtomicBool,
    pid: Mutex<Option<u32>>,
}

struct OperationGuard {
    state: Arc<RuntimeState>,
}

impl Drop for OperationGuard {
    fn drop(&mut self) {
        self.state.clear_pid();
        self.state.running.store(false, Ordering::SeqCst);
    }
}

impl RuntimeState {
    fn begin(self: &Arc<Self>) -> Result<OperationGuard, String> {
        if self.running.swap(true, Ordering::SeqCst) {
            return Err("已有任务正在运行".to_string());
        }
        self.cancelled.store(false, Ordering::SeqCst);
        Ok(OperationGuard {
            state: Arc::clone(self),
        })
    }

    fn set_pid(&self, pid: u32) {
        *self.pid.lock().expect("runtime pid lock poisoned") = Some(pid);
    }

    fn clear_pid(&self) {
        *self.pid.lock().expect("runtime pid lock poisoned") = None;
    }

    fn is_cancelled(&self) -> bool {
        self.cancelled.load(Ordering::SeqCst)
    }

    pub fn stop(&self) -> Result<bool, String> {
        if !self.running.load(Ordering::SeqCst) {
            return Ok(false);
        }

        self.cancelled.store(true, Ordering::SeqCst);
        let pid = *self.pid.lock().map_err(|_| "无法读取任务进程状态")?;
        if let Some(pid) = pid {
            terminate_process_tree(pid)?;
        }
        Ok(true)
    }
}

impl AppPaths {
    pub fn resolve(app: &AppHandle) -> Result<Self, String> {
        let app_data_dir = app
            .path()
            .app_local_data_dir()
            .map_err(|error| format!("无法定位应用数据目录: {error}"))?;
        let data_dir = app_data_dir.join("data");
        let profile_dir = app_data_dir.join("profiles");
        let log_dir = app_data_dir.join("logs");
        let cache_dir = app_data_dir.join("cache");
        let temp_dir = app_data_dir.join("temp");

        for path in [&data_dir, &profile_dir, &log_dir, &cache_dir, &temp_dir] {
            std::fs::create_dir_all(path)
                .map_err(|error| format!("无法创建目录 {}: {error}", path.display()))?;
        }

        if cfg!(debug_assertions) {
            let project_dir = PathBuf::from(env!("CARGO_MANIFEST_DIR"))
                .parent()
                .ok_or("无法定位 Tauri 项目目录")?
                .to_path_buf();
            let workspace_dir = project_dir.parent().ok_or("无法定位工作区目录")?;
            let repository_media_root = project_dir.join("mediacrawler");
            let media_root = if repository_media_root.is_dir() {
                repository_media_root
            } else {
                workspace_dir.join("mediacrawler")
            };
            let development_resources = project_dir.join("src-tauri").join("resources");
            return Ok(Self {
                data_dir,
                profile_dir,
                log_dir,
                cache_dir,
                temp_dir,
                backend: Backend::Development {
                    script: project_dir
                        .join("python-sidecar")
                        .join("crawler_sidecar.py"),
                    media_root,
                },
                browser_dir: Some(development_resources.join("playwright")),
                node_dir: Some(development_resources.join("node")),
                model_dir: Some(development_resources.join("semantic-model")),
            });
        }

        let resource_dir = app
            .path()
            .resource_dir()
            .map_err(|error| format!("无法定位应用资源目录: {error}"))?;
        Ok(Self {
            data_dir,
            profile_dir,
            log_dir,
            cache_dir,
            temp_dir,
            backend: Backend::Bundled(resource_dir.join("backend").join("crawler-backend.exe")),
            browser_dir: Some(resource_dir.join("playwright")),
            node_dir: Some(resource_dir.join("node")),
            model_dir: Some(resource_dir.join("semantic-model")),
        })
    }

    fn command(&self, subcommand: &str) -> Result<Command, String> {
        let mut command = match &self.backend {
            Backend::Bundled(executable) => {
                if !executable.is_file() {
                    return Err(format!("内置后端不存在: {}", executable.display()));
                }
                Command::new(executable)
            }
            Backend::Development { script, media_root } => {
                if !script.is_file() || !media_root.is_dir() {
                    return Err("开发态 Python 后端目录不完整".to_string());
                }
                let mut command = Command::new("uv");
                command
                    .args(["run", "python"])
                    .arg(script)
                    .current_dir(media_root);
                command
            }
        };

        command
            .arg(subcommand)
            .args(["--data-dir"])
            .arg(&self.data_dir)
            .args(["--profile-dir"])
            .arg(&self.profile_dir)
            .args(["--cache-dir"])
            .arg(&self.cache_dir)
            .args(["--temp-dir"])
            .arg(&self.temp_dir);

        if let Some(browser_dir) = &self.browser_dir {
            command.args(["--browser-dir"]).arg(browser_dir);
        }
        if let Some(node_dir) = &self.node_dir {
            command.args(["--node-dir"]).arg(node_dir);
        }
        if let Some(model_dir) = &self.model_dir {
            command.args(["--model-dir"]).arg(model_dir);
        }

        command.env("PYTHONUTF8", "1");
        hide_console_window(&mut command);
        Ok(command)
    }

    pub fn status(&self) -> RuntimeStatus {
        let bundled = matches!(self.backend, Backend::Bundled(_));
        let backend_exists = match &self.backend {
            Backend::Bundled(path) => path.is_file(),
            Backend::Development { script, media_root } => script.is_file() && media_root.is_dir(),
        };
        let browser_ready = self
            .browser_dir
            .as_ref()
            .map(|path| path.is_dir() && contains_file_named(path, "chrome.exe"))
            .unwrap_or(true);
        let node_ready = self
            .node_dir
            .as_ref()
            .map(|path| path.join("node.exe").is_file())
            .unwrap_or(true);
        let health = self.command("health").and_then(|mut command| {
            command
                .output()
                .map_err(|error| format!("运行后端健康检查失败: {error}"))
        });
        let health_payload = health
            .as_ref()
            .ok()
            .and_then(|output| serde_json::from_slice::<HealthPayload>(&output.stdout).ok());
        let backend_ready = backend_exists
            && health.as_ref().is_ok_and(|output| output.status.success())
            && health_payload.as_ref().is_some_and(|payload| payload.ready);
        let semantic_model_ready = health_payload
            .as_ref()
            .is_some_and(|payload| payload.semantic_model_ready);
        let base_ready = backend_ready && browser_ready && node_ready;
        let ready = base_ready && (!bundled || semantic_model_ready);

        RuntimeStatus {
            ready,
            backend_ready,
            browser_ready,
            node_ready,
            semantic_model_ready,
            bundled,
            data_dir: self.data_dir.to_string_lossy().into_owned(),
            message: if !base_ready || bundled && !semantic_model_ready {
                "运行资源不完整，请重新安装应用".to_string()
            } else if semantic_model_ready {
                "内置运行环境已就绪".to_string()
            } else {
                "基础运行环境已就绪，语义模型未安装".to_string()
            },
        }
    }
}

pub fn run_crawl(
    app: AppHandle,
    state: Arc<RuntimeState>,
    platforms: Vec<String>,
) -> Result<bool, String> {
    let _guard = state.begin()?;
    let paths = AppPaths::resolve(&app)?;
    let total = platforms.len().max(1);

    for (index, platform) in platforms.iter().enumerate() {
        if state.is_cancelled() {
            emit_event(&app, "cancelled", "warning", "采集已停止", None, None);
            return Ok(true);
        }

        let progress = ((index * 100) / total) as u8;
        emit_event(
            &app,
            "platformStarted",
            "info",
            &format!("开始采集 {platform}"),
            Some(platform.clone()),
            Some(progress),
        );

        let mut command = paths.command("crawl")?;
        command
            .args(["--platform", platform])
            .args(["--keywords", "龙湖古寨"])
            .args(["--max-notes", "50"])
            .args(["--max-comments", "50"]);
        run_child(&app, &state, command, &paths.log_dir.join("runtime.log"))?;

        if state.is_cancelled() {
            emit_event(&app, "cancelled", "warning", "采集已停止", None, None);
            return Ok(true);
        }

        emit_event(
            &app,
            "platformCompleted",
            "success",
            &format!("{platform} 采集完成"),
            Some(platform.clone()),
            Some((((index + 1) * 100) / total) as u8),
        );
    }

    Ok(false)
}

pub fn run_analysis(
    app: AppHandle,
    state: Arc<RuntimeState>,
    exclude_words: Vec<String>,
) -> Result<bool, String> {
    let _guard = state.begin()?;
    let paths = AppPaths::resolve(&app)?;
    emit_event(
        &app,
        "analysisStarted",
        "info",
        "正在分析评论并生成词云",
        None,
        Some(10),
    );

    let mut command = paths.command("analyze")?;
    for word in &exclude_words {
        command.args(["--exclude-word"]).arg(word);
    }
    run_child(&app, &state, command, &paths.log_dir.join("runtime.log"))?;

    if state.is_cancelled() {
        emit_event(&app, "cancelled", "warning", "分析已停止", None, None);
        return Ok(true);
    }

    results::save_settings(&paths.data_dir, &exclude_words)?;

    emit_event(
        &app,
        "analysisCompleted",
        "success",
        "分析和词云生成完成",
        None,
        Some(100),
    );
    Ok(false)
}

fn run_child(
    app: &AppHandle,
    state: &RuntimeState,
    mut command: Command,
    log_path: &Path,
) -> Result<(), String> {
    let mut child = command
        .stdout(Stdio::piped())
        .stderr(Stdio::piped())
        .spawn()
        .map_err(|error| format!("无法启动内置后端: {error}"))?;
    let pid = child.id();
    state.set_pid(pid);

    let stdout = child.stdout.take().ok_or("无法读取后端标准输出")?;
    let stderr = child.stderr.take().ok_or("无法读取后端错误输出")?;
    let stdout_app = app.clone();
    let stderr_app = app.clone();
    let log_file = OpenOptions::new()
        .create(true)
        .append(true)
        .open(log_path)
        .map_err(|error| format!("无法打开运行日志 {}: {error}", log_path.display()))?;
    let log_file = Arc::new(Mutex::new(log_file));
    let stdout_log = Arc::clone(&log_file);
    let stderr_log = Arc::clone(&log_file);

    let stdout_reader = std::thread::spawn(move || {
        for line in BufReader::new(stdout).lines().map_while(Result::ok) {
            append_log(&stdout_log, "INFO", &line);
            emit_event(&stdout_app, "log", "info", &line, None, None);
        }
    });
    let stderr_reader = std::thread::spawn(move || {
        for line in BufReader::new(stderr).lines().map_while(Result::ok) {
            append_log(&stderr_log, "ERROR", &line);
            emit_event(&stderr_app, "log", "error", &line, None, None);
        }
    });

    let status = child
        .wait()
        .map_err(|error| format!("等待内置后端结束失败: {error}"))?;
    state.clear_pid();
    let _ = stdout_reader.join();
    let _ = stderr_reader.join();

    if status.success() || state.is_cancelled() {
        return Ok(());
    }
    Err(format!("内置后端执行失败，退出码: {:?}", status.code()))
}

fn append_log(log_file: &Mutex<std::fs::File>, level: &str, message: &str) {
    if let Ok(mut file) = log_file.lock() {
        let _ = writeln!(file, "[{level}] {message}");
    }
}

fn emit_event(
    app: &AppHandle,
    kind: &'static str,
    level: &'static str,
    message: &str,
    platform: Option<String>,
    progress: Option<u8>,
) {
    let _ = app.emit(
        "runtime-event",
        RuntimeEventPayload {
            kind,
            level,
            message: message.to_string(),
            platform,
            progress,
        },
    );
}

fn contains_file_named(root: &Path, expected_name: &str) -> bool {
    let Ok(entries) = std::fs::read_dir(root) else {
        return false;
    };
    entries.flatten().any(|entry| {
        let path = entry.path();
        if path.is_dir() {
            contains_file_named(&path, expected_name)
        } else {
            entry
                .file_name()
                .to_string_lossy()
                .eq_ignore_ascii_case(expected_name)
        }
    })
}

#[cfg(target_os = "windows")]
fn hide_console_window(command: &mut Command) {
    use std::os::windows::process::CommandExt;
    command.creation_flags(CREATE_NO_WINDOW);
}

#[cfg(not(target_os = "windows"))]
fn hide_console_window(_command: &mut Command) {}

#[cfg(target_os = "windows")]
fn terminate_process_tree(pid: u32) -> Result<(), String> {
    use std::os::windows::process::CommandExt;

    // Playwright creates browser child processes. Killing only the Python parent
    // leaves those profiles locked, so Windows must terminate the owned tree.
    let status = Command::new("taskkill")
        .args(["/PID", &pid.to_string(), "/T", "/F"])
        .creation_flags(CREATE_NO_WINDOW)
        .status()
        .map_err(|error| format!("停止任务失败: {error}"))?;
    if status.success() {
        Ok(())
    } else {
        Err(format!(
            "停止任务失败，taskkill 退出码: {:?}",
            status.code()
        ))
    }
}

#[cfg(not(target_os = "windows"))]
fn terminate_process_tree(_pid: u32) -> Result<(), String> {
    Err("当前安装包只支持 Windows".to_string())
}
