use std::str;

const HEADER: usize = 76;

#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub enum Error {
    Format,
    Fingerprint,
    Checksum,
}

#[derive(Clone, Copy)]
pub enum System {
    Simplified = 1,
    Traditional = 2,
}

#[derive(Debug, PartialEq)]
pub struct Frequency {
    pub count: u32,
    pub reference: bool,
}

#[derive(Debug, PartialEq)]
pub struct Word<'a> {
    pub frequency: Frequency,
    pub spelling: &'a str,
}

#[derive(Debug, PartialEq)]
pub struct Variant<'a> {
    pub text: &'a str,
    pub count: u32,
    pub reference: bool,
}

/// Variant order breaks ties. Empty encoded strings stand for the lookup key.
#[derive(Clone)]
pub struct Variants<'a> {
    key: &'a str,
    bytes: &'a [u8],
}

impl<'a> Iterator for Variants<'a> {
    type Item = Variant<'a>;

    fn next(&mut self) -> Option<Self::Item> {
        let len = *self.bytes.first()? as usize;
        let flags = number(self.bytes, 1)?;
        let text = if len == 0 {
            self.key
        } else {
            str::from_utf8(self.bytes.get(5..5 + len)?).ok()?
        };
        self.bytes = &self.bytes[5 + len..];
        Some(Variant {
            text,
            count: flags >> 1,
            reference: flags & 1 != 0,
        })
    }
}

pub struct Forms<'a> {
    pub total: u32,
    /// Native-word protection for the accent recovery step.
    pub protect_accent: bool,
    pub variants: Variants<'a>,
}

struct Table<'a> {
    bytes: &'a [u8],
    buckets: u32,
}

fn number(bytes: &[u8], offset: usize) -> Option<u32> {
    Some(u32::from_le_bytes(
        bytes.get(offset..offset.checked_add(4)?)?.try_into().ok()?,
    ))
}

impl<'a> Table<'a> {
    fn parse(bytes: &'a [u8]) -> Result<Self, Error> {
        let first = number(bytes, 0).ok_or(Error::Format)?;
        if first < 8
            || first % 4 != 0
            || first as usize > bytes.len()
            || number(bytes, first as usize - 4) != Some(bytes.len() as u32)
        {
            return Err(Error::Format);
        }
        Ok(Self {
            bytes,
            buckets: first / 4 - 1,
        })
    }

    fn get(&self, key: &[u8], mask: u32) -> Option<(u32, &'a [u8])> {
        if key.is_empty() || key.len() > 255 {
            return None;
        }
        let slot = (crc32fast::hash(key) % self.buckets) as usize * 4;
        let start = number(self.bytes, slot)? as usize;
        let end = number(self.bytes, slot + 4)? as usize;
        let mut bucket = self.bytes.get(start..end)?;
        while !bucket.is_empty() {
            let size = bucket[0] as usize;
            let len = u16::from_le_bytes(bucket.get(1..3)?.try_into().ok()?) as usize;
            let flags = number(bucket, 3)?;
            let value = bucket.get(7 + size..7 + size + len)?;
            if (mask == 0 || flags & mask != 0) && &bucket[7..7 + size] == key {
                return Some((flags, value));
            }
            bucket = &bucket[7 + size + len..];
        }
        None
    }
}

fn frequency(flags: u32) -> Frequency {
    Frequency {
        count: flags >> 3,
        reference: flags & 4 != 0,
    }
}

/// Read-only view of a trusted v2 build. No filesystem, alignment or host-endian assumptions.
pub struct Dictionary<'a> {
    pub frequency_sum: u64,
    words: Table<'a>,
    latin: Table<'a>,
    readings: Table<'a>,
    pairs: Table<'a>,
    hyphens: Table<'a>,
}

impl<'a> Dictionary<'a> {
    /// Check the release fingerprint, CRC and table bounds. Records are decoded on demand.
    pub fn open(data: &'a [u8], expected: &[u8; 32]) -> Result<Self, Error> {
        if data.len() < HEADER || &data[..8] != b"JAWADICT" || number(data, 8) != Some(2) {
            return Err(Error::Format);
        }
        if &data[12..44] != expected {
            return Err(Error::Fingerprint);
        }
        let mut crc = crc32fast::Hasher::new();
        crc.update(&data[..72]);
        crc.update(&data[HEADER..]);
        if Some(crc.finalize()) != number(data, 72) {
            return Err(Error::Checksum);
        }
        let mut rest = &data[HEADER..];
        let mut table = |at| {
            let len = number(data, at).ok_or(Error::Format)? as usize;
            let bytes = rest.get(..len).ok_or(Error::Format)?;
            rest = &rest[len..];
            Table::parse(bytes)
        };
        let result = Self {
            frequency_sum: u64::from_le_bytes(data[44..52].try_into().unwrap()),
            words: table(52)?,
            latin: table(56)?,
            readings: table(60)?,
            pairs: table(64)?,
            hyphens: table(68)?,
        };
        if !rest.is_empty() {
            return Err(Error::Format);
        }
        Ok(result)
    }

    pub fn word(&self, key: &str, system: System) -> Option<Word<'a>> {
        let mut encoded = [0u8; 255];
        let mut len = 0;
        for c in key.chars() {
            if !matches!(c, '\u{a980}'..='\u{a9df}' | '\u{200c}') {
                return None;
            }
            *encoded.get_mut(len)? = c as u8;
            len += 1;
        }
        let (flags, bytes) = self.words.get(&encoded[..len], system as u32)?;
        Some(Word {
            frequency: frequency(flags),
            spelling: str::from_utf8(bytes).ok()?,
        })
    }

    pub fn frequency(&self, key: &str) -> Option<Frequency> {
        self.latin
            .get(key.as_bytes(), 1)
            .map(|(flags, _)| frequency(flags))
    }

    pub fn forms<'k>(&'k self, key: &'k str) -> Option<Forms<'k>> {
        let (_, value) = self.latin.get(key.as_bytes(), 2)?;
        let flags = number(value, 0)?;
        Some(Forms {
            total: flags >> 1,
            protect_accent: flags & 1 != 0,
            variants: Variants {
                key,
                bytes: &value[4..],
            },
        })
    }

    pub fn readings<'k>(&'k self, key: &'k str) -> Variants<'k> {
        let bytes = self
            .readings
            .get(key.as_bytes(), 0)
            .map_or(&[][..], |(_, v)| v);
        Variants { key, bytes }
    }

    pub fn hyphenated(&self, first: &str, second: &str) -> bool {
        if first.len() >= 255
            || second.len() >= 255
            || first.len() + second.len() >= 255
            || first.contains('\0')
            || second.contains('\0')
        {
            return false;
        }
        let mut key = [0u8; 255];
        let end = first.len() + 1 + second.len();
        key[..first.len()].copy_from_slice(first.as_bytes());
        key[first.len() + 1..end].copy_from_slice(second.as_bytes());
        self.pairs.get(&key[..end], 0).is_some()
    }

    pub fn hyphens(&self, key: &str) -> &'a [u8] {
        self.hyphens.get(key.as_bytes(), 0).map_or(&[], |(_, v)| v)
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    fn checksum(bytes: &mut [u8]) {
        let mut crc = crc32fast::Hasher::new();
        crc.update(&bytes[..72]);
        crc.update(&bytes[HEADER..]);
        bytes[72..HEADER].copy_from_slice(&crc.finalize().to_le_bytes());
    }

    fn empty() -> Vec<u8> {
        let mut buf = b"JAWADICT".to_vec();
        buf.extend(2_u32.to_le_bytes());
        buf.resize(52, 0);
        buf.extend(8_u32.to_le_bytes().repeat(5)); // table lengths
        buf.extend([0; 4]); // checksum placeholder
        // Five empty single-bucket tables, each with two offsets.
        buf.extend(8_u32.to_le_bytes().repeat(10));
        checksum(&mut buf);
        buf
    }

    #[test]
    fn reject_bad_header_and_damaged_data() {
        let mut bytes = empty();
        assert_eq!(
            Dictionary::open(&bytes[..75], &[0; 32]).err(),
            Some(Error::Format)
        );
        assert_eq!(
            Dictionary::open(&bytes, &[1; 32]).err(),
            Some(Error::Fingerprint)
        );
        bytes[HEADER] = 0;
        assert_eq!(
            Dictionary::open(&bytes, &[0; 32]).err(),
            Some(Error::Checksum)
        );
        checksum(&mut bytes);
        assert_eq!(
            Dictionary::open(&bytes, &[0; 32]).err(),
            Some(Error::Format)
        );
        bytes[8] = 1;
        assert_eq!(
            Dictionary::open(&bytes, &[0; 32]).err(),
            Some(Error::Format)
        );
    }

    #[test]
    fn misses_and_empty_tables() {
        let bytes = empty();
        let d = Dictionary::open(&bytes, &[0; 32]).unwrap();
        assert!(d.word("ꦲ", System::Simplified).is_none());
        assert!(d.frequency("x").is_none());
        assert!(d.forms(&"é".repeat(128)).is_none());
        assert!(d.readings("").next().is_none());
        assert!(!d.hyphenated("a\0b", "c"));
        assert!(d.hyphens("x").is_empty());
        assert_eq!(d.normalize("Ê\u{ad}ka, 😀\r\n"), "Eka, 😀\r\n");
    }

    #[test]
    fn collision_and_system_filtering() {
        let mut bytes = vec![8, 0, 0, 0, 26, 0, 0, 0];
        for (key, mask) in [(b'a', 1), (b'b', 2)] {
            bytes.extend([1, 1, 0, mask, 0, 0, 0, key, key]);
        }
        let table = Table::parse(&bytes).unwrap();
        assert_eq!(table.get(b"b", 2), Some((2, &b"b"[..])));
        assert_eq!(table.get(b"b", 1), None);
        assert_eq!(table.get(b"c", 0), None);
    }
}
