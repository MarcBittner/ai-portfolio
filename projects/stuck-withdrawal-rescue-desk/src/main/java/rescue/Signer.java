package rescue;

import java.math.BigInteger;
import java.security.GeneralSecurityException;
import org.springframework.dao.EmptyResultDataAccessException;
import org.springframework.jdbc.core.simple.JdbcClient;
import org.springframework.stereotype.Component;
import org.web3j.crypto.Credentials;
import org.web3j.crypto.Hash;
import org.web3j.crypto.Keys;
import org.web3j.crypto.RawTransaction;
import org.web3j.crypto.TransactionEncoder;
import org.web3j.utils.Numeric;
import rescue.Rules.Fees;
import rescue.Rules.Kind;

/**
 * Holds the hot wallet's key. It does not trust its caller: it is told a nonce, a kind and a fee, and reads
 * payee and amount from the record itself, so a faulty caller cannot redirect or enlarge a payment.
 * The key is random, lives in memory and is thrown away at reset. A real desk puts an HSM or MPC service here.
 */
@Component
public class Signer {
    public static final long PAY_GAS = 80_000;
    public static final long CANCEL_GAS = 21_000;

    public record Signed(String hash, String raw) {}

    private record Order(String payee, long amount, String token, long ceiling) {}

    private final JdbcClient db;
    private Credentials key;

    public Signer(JdbcClient db) { this.db = db; }

    public String newKey() {
        key = randomKey();
        return Keys.toChecksumAddress(key.getAddress());
    }

    static Credentials randomKey() {
        try {
            return Credentials.create(Keys.createEcKeyPair());
        } catch (GeneralSecurityException e) {
            throw new IllegalStateException(e);
        }
    }

    public Signed sign(long nonce, Kind kind, Fees fees) {
        Order order;
        try {
            order = db.sql("""
                    SELECT w.payee, w.amount, h.token, h.ceiling FROM nonce_slot s
                    JOIN withdrawal w ON w.id = s.withdrawal_id CROSS JOIN wallet h
                    WHERE s.nonce = ? AND s.phase = 'OPEN'""").param(nonce).query(Order.class).single();
        } catch (EmptyResultDataAccessException e) {
            throw new Problem(409, "signer-refused", "The signer refused: nonce " + nonce + " is not open for any withdrawal.");
        }
        if (fees.max() > order.ceiling()) {
            throw new Problem(409, "signer-refused", "The signer refused: the fee is above the ceiling.");
        }
        return kind == Kind.PAY
                ? signWith(key, nonce, order.token(), Node.transferData(order.payee(), order.amount()), PAY_GAS, fees)
                : signWith(key, nonce, key.getAddress(), "0x", CANCEL_GAS, fees);
    }

    static Signed signWith(Credentials key, long nonce, String to, String data, long gas, Fees fees) {
        var tx = RawTransaction.createTransaction(Node.CHAIN_ID, BigInteger.valueOf(nonce), BigInteger.valueOf(gas), to,
                BigInteger.ZERO, data, BigInteger.valueOf(fees.tip()), BigInteger.valueOf(fees.max()));
        String raw = Numeric.toHexString(TransactionEncoder.signMessage(tx, Node.CHAIN_ID, key));
        return new Signed(Hash.sha3(raw), raw);
    }
}
