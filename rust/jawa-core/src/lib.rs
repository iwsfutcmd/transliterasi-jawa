//! Experimental Javanese core. The caller owns the portable dictionary bytes.
#![forbid(unsafe_code)]

mod dictionary;
pub use dictionary::{Dictionary, Error, Forms, Frequency, System, Variant, Variants, Word};

mod normalize;
mod segment;
pub use segment::Segmenter;
