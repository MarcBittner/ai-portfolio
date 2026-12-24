//! What travels between the services.
use ed25519_dalek::{Signature, Signer as _, SigningKey, Verifier as _, VerifyingKey};
use serde::{Deserialize, Serialize};

#[derive(Debug, Clone, PartialEq, Eq, Serialize, Deserialize)]
#[serde(tag = "do", rename_all = "kebab-case")]
pub enum Order {
    Approve { account: String },
    Mint { to: String, amount: u64 },
    Redeem { from: String, amount: u64, pay_to: String },
    Swap { to: String, amount: u64, price: u16 },
    /// The public window. Needs no signature: whoever pays gets tokens.
    Buy { to: String, amount: u64 },
    Price { price: u16 },
    EmergencyPrice { price: u16 },
    Pause,
    Start,
    Queue { give_every_role_to: String },
    Cancel,
    Execute,
    Compared { matches: bool, says: String },
}

/// The exact text that is signed. `id` is used once, `minute` is when it was made.
#[derive(Debug, Clone, Serialize, Deserialize)]
pub struct Body {
    pub system: String,
    pub id: String,
    pub minute: u64,
    #[serde(flatten)]
    pub order: Order,
}

#[derive(Debug, Clone, Serialize, Deserialize)]
pub struct Signed {
    pub body: String,
    pub signatures: Vec<RoleSignature>,
}

#[derive(Debug, Clone, Serialize, Deserialize)]
pub struct RoleSignature {
    pub role: String,
    pub signature: String,
}

#[derive(Debug, Clone, Serialize, Deserialize)]
pub struct Refusal {
    pub error: String,
}

#[derive(Debug, Clone, Default, Serialize, Deserialize)]
pub struct Account {
    pub name: String,
    pub tokens: u64,
    pub approved: bool,
    pub paid_in: u64,
    pub paid_out: u64,
}

/// What everybody can read from the ledger.
#[derive(Debug, Clone, Serialize, Deserialize)]
pub struct Book {
    pub system: String,
    pub minute: u64,
    pub tokens: u64,
    pub price: u16,
    pub price_hour: u64,
    pub pending_price: Option<(u16, u64)>,
    /// Who paused, if it is paused.
    pub paused: Option<String>,
    pub pause_reason: String,
    pub last_compared: u64,
    /// What the last comparison reported. None before the first one.
    pub last_matched: Option<bool>,
    /// Hour in which an admin change was queued.
    pub change_queued: Option<u64>,
    /// An amount above a cap went through.
    pub over_cap: bool,
    pub accounts: Vec<Account>,
}

/// Money that moved the bonds: buying in the window adds, paying out takes.
#[derive(Debug, Clone, Serialize, Deserialize)]
pub struct Cash {
    pub into_bonds: u64,
    pub out_of_bonds: u64,
}

#[derive(Debug, Clone, Serialize, Deserialize)]
pub struct Statement {
    pub minute: u64,
    pub bonds: u64,
    pub price: u16,
}

pub fn new_id() -> String {
    hex::encode(rand::random::<[u8; 12]>())
}

pub fn sign(key: &SigningKey, text: &str) -> String {
    hex::encode(key.sign(text.as_bytes()).to_bytes())
}

pub fn verify(public_hex: &str, text: &str, signature_hex: &str) -> bool {
    let key = hex::decode(public_hex).ok().and_then(|b| <[u8; 32]>::try_from(b).ok()).and_then(|b| VerifyingKey::from_bytes(&b).ok());
    let signature = hex::decode(signature_hex).ok().and_then(|b| <[u8; 64]>::try_from(b).ok()).map(|b| Signature::from_bytes(&b));
    matches!((key, signature), (Some(k), Some(s)) if k.verify(text.as_bytes(), &s).is_ok())
}

pub fn public_hex(key: &SigningKey) -> String {
    hex::encode(key.verifying_key().to_bytes())
}

pub fn read_key(path: &std::path::Path) -> Result<SigningKey, String> {
    let text = std::fs::read_to_string(path).map_err(|e| format!("{}: {e}", path.display()))?;
    let bytes: [u8; 32] = hex::decode(text.trim()).ok().and_then(|b| b.try_into().ok()).ok_or_else(|| format!("{}: not a key", path.display()))?;
    Ok(SigningKey::from_bytes(&bytes))
}
