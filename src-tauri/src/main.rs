mod results;
mod runtime;

use std::{process::Command, sync::Arc};

use runtime::{AppPaths, RuntimeState, RuntimeStatus};
use tauri::State;

#[tauri::command]
fn check_runtime(app: tauri::AppHandle) -> Result<RuntimeStatus, String> {
    Ok(AppPaths::resolve(&app)?.status())
}

#[tauri::command]
async fn start_crawl(
    app: tauri::AppHandle,
    state: State<'_, Arc<RuntimeState>>,
    platforms: Vec<String>,
) -> Result<bool, String> {
    if platforms.is_empty() {
        return Err("请至少选择一个平台".to_string());
    }
    let state = Arc::clone(&state);
    tauri::async_runtime::spawn_blocking(move || runtime::run_crawl(app, state, platforms))
        .await
        .map_err(|error| format!("采集任务异常结束: {error}"))?
}

#[tauri::command]
async fn analyze_data(
    app: tauri::AppHandle,
    state: State<'_, Arc<RuntimeState>>,
    exclude_words: Vec<String>,
) -> Result<bool, String> {
    let state = Arc::clone(&state);
    tauri::async_runtime::spawn_blocking(move || runtime::run_analysis(app, state, exclude_words))
        .await
        .map_err(|error| format!("分析任务异常结束: {error}"))?
}

#[tauri::command]
fn stop_current_task(
    app: tauri::AppHandle,
    state: State<'_, Arc<RuntimeState>>,
) -> Result<bool, String> {
    let stopped = state.stop()?;
    if stopped {
        let _ = tauri::Emitter::emit(&app, "runtime-stop-requested", ());
    }
    Ok(stopped)
}

#[tauri::command]
fn get_analysis_results(app: tauri::AppHandle) -> Result<results::AnalysisResults, String> {
    let paths = AppPaths::resolve(&app)?;
    results::load(&paths.data_dir)
}

#[tauri::command]
fn get_analysis_settings(app: tauri::AppHandle) -> Result<results::AnalysisSettings, String> {
    let paths = AppPaths::resolve(&app)?;
    results::load_settings(&paths.data_dir)
}

#[tauri::command]
fn open_data_folder(app: tauri::AppHandle) -> Result<(), String> {
    let paths = AppPaths::resolve(&app)?;
    Command::new("explorer.exe")
        .arg(&paths.data_dir)
        .spawn()
        .map_err(|error| format!("打开结果目录失败: {error}"))?;
    Ok(())
}

fn main() {
    let runtime_state = Arc::new(RuntimeState::default());
    let exit_state = Arc::clone(&runtime_state);
    let app = tauri::Builder::default()
        .manage(runtime_state)
        .invoke_handler(tauri::generate_handler![
            check_runtime,
            start_crawl,
            analyze_data,
            stop_current_task,
            get_analysis_results,
            get_analysis_settings,
            open_data_folder,
        ])
        .build(tauri::generate_context!())
        .expect("failed to build Tauri application");

    app.run(move |_app_handle, event| {
        if matches!(
            event,
            tauri::RunEvent::ExitRequested { .. } | tauri::RunEvent::Exit
        ) {
            let _ = exit_state.stop();
        }
    });
}
