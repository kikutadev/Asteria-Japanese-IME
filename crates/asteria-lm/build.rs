//! llama.cpp(third_party/llama.cpp、コミット固定)を静的ライブラリとして作り、C のシムと
//! つなぐ(docs/SPEC.md 6.4、docs/adr/0006)。
//!
//! `ASTERIA_LM_NO_NATIVE=1` なら何も作らない。リンクしない `cargo check` / `clippy` を
//! 別ターゲット向けに回すときに使う(例: Linux 上での windows-gnu の clippy)。

use std::path::PathBuf;

fn main() {
    println!("cargo:rerun-if-changed=csrc/shim.c");
    println!("cargo:rerun-if-env-changed=ASTERIA_LM_NO_NATIVE");
    if std::env::var_os("ASTERIA_LM_NO_NATIVE").is_some() {
        return;
    }
    let root = PathBuf::from(std::env::var("CARGO_MANIFEST_DIR").unwrap_or_default())
        .join("../../third_party/llama.cpp");
    if !root.join("CMakeLists.txt").exists() {
        panic!(
            "{} がない。`git submodule update --init` を実行する",
            root.display()
        );
    }
    println!(
        "cargo:rerun-if-changed={}",
        root.join("include/llama.h").display()
    );

    let mut config = cmake::Config::new(&root);
    // llama.cpp は CMP0091 が NEW なので、VC ランタイムは CMAKE_MSVC_RUNTIME_LIBRARY で決まる。
    // Rust 側(crt-static なら /MT)とそろえないと、リンクで衝突する(LNK2038)。
    if std::env::var("CARGO_CFG_TARGET_ENV").as_deref() == Ok("msvc") {
        let static_crt = std::env::var("CARGO_CFG_TARGET_FEATURE")
            .unwrap_or_default()
            .split(',')
            .any(|f| f == "crt-static");
        config.define(
            "CMAKE_MSVC_RUNTIME_LIBRARY",
            if static_crt {
                "MultiThreaded"
            } else {
                "MultiThreadedDLL"
            },
        );
    }
    if std::env::var("CARGO_CFG_TARGET_OS").as_deref() == Ok("macos")
        && std::env::var("CARGO_CFG_TARGET_ARCH").as_deref() == Ok("aarch64")
    {
        // macOS 配布用: Metal Toolchain で default.metallib を作る。
        println!("cargo:rerun-if-env-changed=ASTERIA_PRECOMPILE_METAL");
        let precompile = std::env::var("ASTERIA_PRECOMPILE_METAL").as_deref() == Ok("1");
        config.define(
            "GGML_METAL_EMBED_LIBRARY",
            if precompile { "OFF" } else { "ON" },
        );
    }
    let dst = config
        .profile("Release")
        .define("BUILD_SHARED_LIBS", "OFF")
        .define("LLAMA_BUILD_COMMON", "OFF")
        .define("LLAMA_BUILD_TESTS", "OFF")
        .define("LLAMA_BUILD_TOOLS", "OFF")
        .define("LLAMA_BUILD_EXAMPLES", "OFF")
        .define("LLAMA_BUILD_SERVER", "OFF")
        .define("LLAMA_BUILD_APP", "OFF")
        .define("LLAMA_OPENSSL", "OFF")
        // 実行する機械の命令セットに依存させず、どこでも同じバイナリにする。
        .define("GGML_NATIVE", "OFF")
        .define("GGML_OPENMP", "OFF")
        .build();

    for dir in ["lib", "lib64"] {
        println!("cargo:rustc-link-search=native={}", dst.join(dir).display());
    }

    cc::Build::new()
        .file("csrc/shim.c")
        .include(root.join("include"))
        .include(root.join("ggml/include"))
        .compile("asteria_lm_shim");

    for lib in ["llama", "ggml", "ggml-cpu", "ggml-base"] {
        println!("cargo:rustc-link-lib=static={lib}");
    }
    let target = std::env::var("CARGO_CFG_TARGET_OS").unwrap_or_default();
    match target.as_str() {
        "linux" => {
            println!("cargo:rustc-link-lib=dylib=stdc++");
            println!("cargo:rustc-link-lib=dylib=m");
        }
        "macos" => {
            // llama.cpp の CMake は macOS で Metal / BLAS / Accelerate を既定で
            // 有効にし、ggml-metal / ggml-blas も作る。作られたものだけを
            // リンクする(GGML_METAL=OFF 等の構成でも壊れないように)。
            for lib in ["ggml-metal", "ggml-blas"] {
                let built = ["lib", "lib64"]
                    .iter()
                    .any(|dir| dst.join(dir).join(format!("lib{lib}.a")).exists());
                if built {
                    println!("cargo:rustc-link-lib=static={lib}");
                }
            }
            println!("cargo:rustc-link-lib=dylib=c++");
            println!("cargo:rustc-link-lib=framework=Accelerate");
            println!("cargo:rustc-link-lib=framework=Metal");
            println!("cargo:rustc-link-lib=framework=Foundation");
        }
        // ggml-cpu が CPU の情報をレジストリから読む。
        "windows" => println!("cargo:rustc-link-lib=dylib=advapi32"),
        _ => {}
    }
}
