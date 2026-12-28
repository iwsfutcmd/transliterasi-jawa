//! Own the validated dictionary and its backing storage for the Python object's lifetime.
use jawa_core::Dictionary;
use pyo3::exceptions::PyValueError;
use pyo3::prelude::*;
use std::path::PathBuf;

self_cell::self_cell!(
    struct Storage {
        owner: Vec<u8>,
        #[covariant]
        dependent: Dictionary,
    }
);

#[pyclass(frozen, module = "_jawa_icu4x._native")]
pub struct PackedNormalizer(Storage);

#[pymethods]
impl PackedNormalizer {
    #[new]
    fn new(path: PathBuf, fingerprint: &[u8]) -> PyResult<Self> {
        let expected = fingerprint
            .try_into()
            .map_err(|_| PyValueError::new_err("expected a 32-byte fingerprint"))?;
        let data = std::fs::read(path)?;
        Storage::try_new(data, |bytes| Dictionary::open(bytes, expected))
            .map(Self)
            .map_err(|err| PyValueError::new_err(format!("invalid packed dictionary ({err:?})")))
    }

    fn __call__(&self, py: Python<'_>, text: &str) -> String {
        py.detach(|| self.0.borrow_dependent().normalize(text))
    }
}
