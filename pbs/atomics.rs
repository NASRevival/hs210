use portable_atomic::{AtomicU64, Ordering};

fn main() {
    assert!(AtomicU64::is_lock_free(), "check ARM kuser helper support");
    let start = u32::MAX as u64 - 2;
    let counter = AtomicU64::new(start);
    std::thread::scope(|scope| {
        for _ in 0..2 {
            scope.spawn(|| {
                for _ in 0..4096 {
                    counter.fetch_add(1, Ordering::SeqCst);
                }
            });
        }
    });
    let count = counter.load(Ordering::Acquire);
    assert_eq!(count, start + 8192);
    println!("Lock-free ARM counter reached {count}");
}
