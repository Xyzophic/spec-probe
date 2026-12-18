// Synthetic subscription discount in whole percentage points.
// Change request. Add five points for orders of at least 20 seats and at
// least 12 months. Preserve the discount in every other case.
fn volume(seats: u8) -> u8 {
    match seats {
        0..=9 => 0,
        10..=49 => 5,
        _ => 10,
    }
}

pub fn before(seats: u8, months: u8) -> u8 {
    volume(seats) + if months >= 24 { 5 } else { 0 }
}

pub fn proposed(seats: u8, months: u8) -> u8 {
    let duration = match months {
        0..=11 => 0,
        12..=23 => 1,
        _ => 2,
    };
    let loyalty = if duration == 2 { 5 } else { 0 };
    let promo = if duration != 0 && seats.saturating_sub(9) >= 10 { 5 } else { 0 };
    volume(seats) + loyalty + promo
}

pub fn corrected(seats: u8, months: u8) -> u8 {
    before(seats, months) + if seats >= 20 && months >= 12 { 5 } else { 0 }
}
