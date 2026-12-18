// Stream three raw tables, one per real crate function, in fixed row-major order.
use std::io::{self, Write};

fn main() -> io::Result<()> {
    let mut out = io::stdout().lock();
    let functions: [fn(u8, u8) -> u8; 3] = [
        num_integer::average_floor,
        num_integer::average_ceil,
        num_integer::gcd,
    ];
    for f in functions {
        let mut table = Vec::with_capacity(65536);
        for x in 0..=255 {
            for y in 0..=255 {
                table.push(f(x, y));
            }
        }
        out.write_all(&table)?;
    }
    out.flush()
}
