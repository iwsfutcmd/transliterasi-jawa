mod normalize;

use icu_experimental::transliterate::{RuleCollection, Transliterator};
use pyo3::exceptions::PyValueError;
use pyo3::prelude::*;
use std::cell::RefCell;
use std::collections::HashMap;
use std::sync::Arc;

// ICU4X transliterators cannot cross threads. Python can share the rules,
// and each thread compiles at most one copy per transform ID at a time.
thread_local! {
    static COMPILED: RefCell<HashMap<String, (Arc<str>, Transliterator)>> = RefCell::default();
}

#[pyclass(frozen, name = "Transliterator", module = "_jawa_icu4x")]
struct Transform {
    id: String,
    rules: Arc<str>,
}

#[pymethods]
impl Transform {
    #[new]
    fn new(id: String, rules: &str) -> Self {
        Self {
            id,
            rules: rules.into(),
        }
    }

    fn transliterate(&self, text: String) -> PyResult<String> {
        COMPILED.with_borrow_mut(|cache| {
            if let Some((rules, tr)) = cache.get(&self.id)
                && Arc::ptr_eq(rules, &self.rules)
            {
                return Ok(tr.transliterate(text));
            }
            let locale = self
                .id
                .parse()
                .map_err(|_| PyValueError::new_err(format!("Invalid transform ID {}", self.id)))?;
            let mut collection = RuleCollection::default();
            collection.register_source(&locale, &self.rules, [], false, true);
            let provider = collection.as_provider();
            let tr = Transliterator::try_new_unstable(&provider, &provider, &provider, &locale)
                .map_err(|e| {
                    PyValueError::new_err(format!("{} failed to compile ({e})", self.id))
                })?;
            let result = tr.transliterate(text);
            cache.insert(self.id.clone(), (self.rules.clone(), tr));
            Ok(result)
        })
    }
}

#[pymodule]
fn _native(m: &Bound<'_, PyModule>) -> PyResult<()> {
    // Checked against the locked dependency by test_versions.py.
    m.add("ICU_EXPERIMENTAL_VERSION", "0.7.0")?;
    m.add_class::<normalize::PackedNormalizer>()?;
    m.add_class::<normalize::PackedSegmenter>()?;
    m.add_class::<Transform>()
}
