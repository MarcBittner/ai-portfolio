//! A small running system: four services that speak HTTP, and a thief. The ledger stands in for a token
//! contract, the signer for a cloud key service. The rules here are written again on purpose and share
//! no arithmetic with the search, so that the two can disagree.
pub mod child;
pub mod clock;
pub mod custodian;
pub mod ledger;
pub mod signer;
pub mod system;
pub mod thief;
pub mod watcher;
pub mod wire;
