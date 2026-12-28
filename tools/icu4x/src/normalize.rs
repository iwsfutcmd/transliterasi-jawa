//! Own the validated dictionary and its backing storage for the Python object's lifetime.
use jawa_core::Dictionary;
use pyo3::exceptions::PyValueError;
use pyo3::prelude::*;
use std::fs::File;
use std::path::PathBuf;

enum Buffer {
    Owned(Vec<u8>),
    Mapped(memmap2::Mmap),
}

impl Buffer {
    fn bytes(&self) -> &[u8] {
        match self {
            Self::Owned(v) => v,
            Self::Mapped(m) => m,
        }
    }
}

self_cell::self_cell!(
    struct Storage {
        owner: Buffer,
        #[covariant]
        dependent: Dictionary,
    }
);

#[pyclass(frozen, module = "_jawa_icu4x._native")]
pub struct PackedNormalizer(Storage);

#[pymethods]
impl PackedNormalizer {
    #[new]
    #[pyo3(signature = (path, fingerprint, *, mmap=false))]
    fn new(path: PathBuf, fingerprint: &[u8], mmap: bool) -> PyResult<Self> {
        let expected = fingerprint
            .try_into()
            .map_err(|_| PyValueError::new_err("expected a 32-byte fingerprint"))?;
        let data = if mmap {
            let file = File::open(path)?;
            let metadata = file.metadata()?;
            if !metadata.is_file() || metadata.len() == 0 {
                return Err(PyValueError::new_err("expected a nonempty dictionary file"));
            }
            // SAFETY: mmap is explicitly restricted to immutable release files.
            // The caller must prevent writes and truncation for this object's
            // lifetime. Storage drops the borrowed dictionary before the map.
            Buffer::Mapped(unsafe { memmap2::Mmap::map(&file)? })
        } else {
            Buffer::Owned(std::fs::read(path)?)
        };
        Storage::try_new(data, |buffer| Dictionary::open(buffer.bytes(), expected))
            .map(Self)
            .map_err(|err| PyValueError::new_err(format!("invalid packed dictionary ({err:?})")))
    }

    fn __call__(&self, py: Python<'_>, text: &str) -> String {
        py.detach(|| self.0.borrow_dependent().normalize(text))
    }
}
