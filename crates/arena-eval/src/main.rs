use arena_eval::*;
use arena_sim::Library;

fn main() -> Result<(), Box<dyn std::error::Error>> {
    let args: Vec<String> = std::env::args().collect();
    let lib = Library::load()?;
    let n = args.get(2).map(|s| s.parse::<usize>()).transpose()?;
    match args.get(1).map(String::as_str) {
        Some("bench") => {
            let r = bench::run(&lib, n.unwrap_or(1000));
            if let Some(path) = args.get(3) {
                std::fs::write(path, serde_json::to_string_pretty(&r)?)?;
            }
        }
        _ => eprintln!("usage : arena-eval bench [parties] [rapport.json]"),
    }
    Ok(())
}
