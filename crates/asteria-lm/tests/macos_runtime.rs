#![cfg(all(target_os = "macos", target_arch = "aarch64"))]

// The runtime is process-wide. Keep mode changes out of the model unit tests.
#[test]
fn static_metal_respects_device_selection() {
    let best = asteria_lm::init_runtime(None, true, true);
    assert!(!best.using_dynamic);
    assert_eq!(best.has_gpu, best.is_integrated);
    if best.has_gpu {
        assert!(!best.gpu_name.is_empty());
        assert!(best.gpu_vram_bytes >= 3 << 30);
    }
    for (enabled, integrated) in [(false, true), (true, false)] {
        let cpu = asteria_lm::init_runtime(None, enabled, integrated);
        assert!(!cpu.has_gpu);
        assert!(!cpu.is_integrated);
        assert!(cpu.gpu_name.is_empty());
        assert_eq!(cpu.gpu_vram_bytes, 0);
    }
    let restored = asteria_lm::init_runtime(None, true, true);
    assert_eq!(restored.has_gpu, best.has_gpu);
    assert_eq!(restored.gpu_name, best.gpu_name);
}
