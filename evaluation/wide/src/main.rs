// Fixed call sites and benchmark helpers. No expressions or paths come from the input.
use std::io::{self, BufRead, Write};
use std::time::Duration;

fn small(x: u64) -> u32 {
    u32::try_from(x).expect("expected a 32-bit input")
}

fn allocation(payload: u32, header: u32) -> (u32, u32) {
    let narrow = payload
        .saturating_add(header)
        .checked_next_multiple_of(64)
        .unwrap_or(u32::MAX);
    let aligned = (u64::from(payload) + u64::from(header)).next_multiple_of(64);
    (narrow, u32::try_from(aligned).unwrap_or(u32::MAX))
}

fn quota(used: u32, free: u32, cap: u32) -> (u32, u32) {
    let excess = used.saturating_sub(free);
    let (blocks, _) = num_integer::div_rem(excess, 1024);
    (blocks.min(cap), excess.div_ceil(1024).min(cap))
}

fn compare(name: &str, values: &[u64]) -> (u64, u64) {
    match (name, values) {
        ("mean", &[x, y]) => (
            num_integer::average_floor(small(x), small(y)).into(),
            num_integer::average_ceil(small(x), small(y)).into(),
        ),
        ("midpoint", &[x, y]) => (num_integer::average_floor(x, y), x.midpoint(y)),
        ("elapsed", &[ticks]) => {
            let duration = Duration::from_nanos(ticks);
            (
                duration.as_millis().try_into().unwrap(),
                duration.as_secs() * 1000 + u64::from(duration.subsec_millis()),
            )
        }
        ("pages", &[size]) => (
            num_integer::div_ceil(size, 4096),
            size.saturating_add(4095) / 4096,
        ),
        ("deadline", &[now, delay, limit]) => (
            now.saturating_add(delay.min(limit)),
            now.wrapping_add(delay).min(now.saturating_add(limit)),
        ),
        ("range", &[start, end, cap]) if start <= end => (
            end.min(cap).saturating_sub(start),
            end.min(cap).abs_diff(start),
        ),
        ("allocation", &[payload, header]) => {
            let (a, b) = allocation(small(payload), small(header));
            (a.into(), b.into())
        }
        ("quota", &[used, free, cap]) => {
            let (a, b) = quota(small(used), small(free), small(cap));
            (a.into(), b.into())
        }
        _ => panic!("unknown case, wrong arity or out-of-domain input"),
    }
}

fn main() -> io::Result<()> {
    let mut out = io::BufWriter::new(io::stdout().lock());
    for line in io::stdin().lock().lines() {
        let line = line?;
        let mut fields = line.split_ascii_whitespace();
        let name = fields.next().unwrap();
        let values: Vec<u64> = fields.map(|s| s.parse().unwrap()).collect();
        let (a, b) = compare(name, &values);
        writeln!(out, "{a} {b}")?;
    }
    out.flush()
}
