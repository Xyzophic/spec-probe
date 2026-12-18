// Standalone examples. Widen before adding so the full byte range is valid.
pub fn lower(x: u8, y: u8) -> u8 {
    ((u16::from(x) + u16::from(y)) / 2) as u8
}

pub fn upper(x: u8, y: u8) -> u8 {
    ((u16::from(x) + u16::from(y) + 1) / 2) as u8
}
