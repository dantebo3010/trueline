/// The ledger keeps at most this many entries in memory.
pub const MAX_ENTRIES: usize = 10_000;

pub struct Ledger {
    entries: Vec<String>,
}

impl Ledger {
    pub fn record(&mut self, entry: String) {
        if self.entries.len() == MAX_ENTRIES {
            self.entries.remove(0);
        }
        self.entries.push(entry);
    }
}
