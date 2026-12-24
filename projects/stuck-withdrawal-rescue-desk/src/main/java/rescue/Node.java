package rescue;

import jakarta.annotation.PreDestroy;
import java.io.File;
import java.io.IOException;
import java.math.BigInteger;
import java.net.ServerSocket;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.Arrays;
import java.util.List;
import java.util.Map;
import java.util.TreeMap;
import java.util.concurrent.TimeUnit;
import okhttp3.OkHttpClient;
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.core.env.Environment;
import org.springframework.stereotype.Component;
import org.web3j.abi.FunctionEncoder;
import org.web3j.abi.TypeReference;
import org.web3j.abi.datatypes.Address;
import org.web3j.abi.datatypes.Event;
import org.web3j.abi.datatypes.Function;
import org.web3j.abi.datatypes.generated.Uint256;
import org.web3j.crypto.ContractUtils;
import org.web3j.crypto.Credentials;
import org.web3j.crypto.Keys;
import org.web3j.crypto.RawTransaction;
import org.web3j.crypto.TransactionEncoder;
import org.web3j.protocol.Web3j;
import org.web3j.protocol.core.DefaultBlockParameter;
import org.web3j.protocol.core.DefaultBlockParameterName;
import org.web3j.protocol.core.Request;
import org.web3j.protocol.core.Response;
import org.web3j.protocol.core.methods.request.EthFilter;
import org.web3j.protocol.core.methods.request.Transaction;
import org.web3j.protocol.core.methods.response.TransactionReceipt;
import org.web3j.protocol.http.HttpService;
import org.web3j.utils.Numeric;

/** A private Ethereum node (anvil) run as a child process, and the few calls the desk makes to it. */
@Component
public class Node {
    public static final long CHAIN_ID = 31337;
    private static final Logger log = LoggerFactory.getLogger(Node.class);
    private static final Event TRANSFER = new Event("Transfer",
            List.of(new TypeReference<Address>(true) {}, new TypeReference<Address>(true) {}, new TypeReference<Uint256>() {}));

    public record Mined(long block, boolean ok) {}

    public record Transfer(String hash, String from, String to, long amount, long block) {}

    public static class Any extends Response<Object> {}

    /** The node was reached and said no. */
    public static class Refused extends RuntimeException {
        Refused(String message) { super(message); }
    }

    private final String binary;
    private final OkHttpClient http = new OkHttpClient.Builder()
            .connectTimeout(2, TimeUnit.SECONDS).readTimeout(8, TimeUnit.SECONDS).build();
    private Process process;
    private HttpService service;
    private Web3j web3;
    private Credentials issuer;

    public Node(Environment env) {
        String arch = System.getProperty("os.arch").equals("aarch64") ? "arm64" : "amd64";
        binary = env.getProperty("ANVIL_BIN", "web/node_modules/@foundry-rs/anvil-linux-" + arch + "/bin/anvil");
    }

    /** Starts an empty chain. Whatever the previous one held is gone. */
    public synchronized void restart() {
        stop();
        try {
            int port;
            try (var socket = new ServerSocket(0)) {
                port = socket.getLocalPort();
            }
            Path home = Files.createTempDirectory("anvil");
            var command = new ProcessBuilder(new File(binary).getAbsolutePath(), "--host", "127.0.0.1", "--port", "" + port,
                    "--chain-id", "" + CHAIN_ID, "--no-mining", "--accounts", "1", "--silent")
                    .directory(home.toFile()).redirectErrorStream(true)
                    .redirectOutput(ProcessBuilder.Redirect.DISCARD);
            command.environment().put("HOME", home.toString());
            process = command.start();
            service = new HttpService("http://127.0.0.1:" + port, http);
            web3 = Web3j.build(service);
            for (int i = 0; !answers(); i++) {
                if (i == 100 || !process.isAlive()) throw new IOException("anvil did not start");
                Thread.sleep(100);
            }
            issuer = Credentials.create(Keys.createEcKeyPair());
            setBalance(issuer.getAddress(), BigInteger.TEN.pow(20));
        } catch (Exception e) {
            log.error("node start failed", e);
            throw Problem.nodeSilent();
        }
    }

    @PreDestroy
    public synchronized void stop() {
        if (process != null) {
            process.destroyForcibly();
            try {
                process.waitFor(5, TimeUnit.SECONDS);
            } catch (InterruptedException e) {
                Thread.currentThread().interrupt();
            }
        }
    }

    public boolean answers() {
        try {
            return web3 != null && !web3.ethBlockNumber().send().hasError();
        } catch (IOException e) {
            return false;
        }
    }

    // ---- what any Ethereum node offers

    public long block() { return send(web3.ethBlockNumber()).getBlockNumber().longValueExact(); }

    /** The wallet's next nonce as of one block. */
    public long nextNonce(String address, long block) {
        return send(web3.ethGetTransactionCount(address, DefaultBlockParameter.valueOf(BigInteger.valueOf(Math.max(block, 0)))))
                .getTransactionCount().longValueExact();
    }

    public BigInteger ether(String address) {
        return send(web3.ethGetBalance(address, DefaultBlockParameterName.LATEST)).getBalance();
    }

    public long tokens(String token, String address) {
        String data = FunctionEncoder.encode(new Function("balanceOf", List.of(new Address(address)), List.of()));
        return Numeric.toBigInt(send(web3.ethCall(Transaction.createEthCallTransaction(address, token, data),
                DefaultBlockParameterName.LATEST)).getValue()).longValueExact();
    }

    /** Runs a call without a transaction. Returns the reason it would fail, or null. */
    public String wouldFail(String from, String token, String data) {
        var answer = raw(web3.ethCall(Transaction.createEthCallTransaction(from, token, data), DefaultBlockParameterName.LATEST));
        return answer.hasError() ? answer.getError().getMessage() : null;
    }

    public void sendRaw(String raw) { send(web3.ethSendRawTransaction(raw)); }

    public Mined receipt(String hash) {
        return send(web3.ethGetTransactionReceipt(hash)).getTransactionReceipt()
                .map((TransactionReceipt r) -> new Mined(r.getBlockNumber().longValueExact(), r.isStatusOK())).orElse(null);
    }

    /** Every token payment that left an address, read from the chain's own event log. */
    public List<Transfer> transfersFrom(String token, String address) {
        var filter = new EthFilter(DefaultBlockParameterName.EARLIEST, DefaultBlockParameterName.LATEST, token)
                .addSingleTopic(org.web3j.abi.EventEncoder.encode(TRANSFER))
                .addSingleTopic(Numeric.toHexStringWithPrefixZeroPadded(Numeric.toBigInt(address), 64));
        return send(web3.ethGetLogs(filter)).getLogs().stream().map(l -> (org.web3j.protocol.core.methods.response.Log) l.get())
                .map(l -> new Transfer(l.getTransactionHash(), address, "0x" + l.getTopics().get(2).substring(26),
                        Numeric.toBigInt(l.getData()).longValueExact(), l.getBlockNumber().longValueExact())).toList();
    }

    /** nonce to transaction hash, for everything this node still holds for one sender. */
    @SuppressWarnings("unchecked")
    public Map<Long, String> pool(String address) {
        var content = (Map<String, Map<String, Map<String, Map<String, Object>>>>) call("txpool_content");
        var held = new TreeMap<Long, String>();
        for (var part : content.values()) {
            part.forEach((sender, byNonce) -> {
                if (sender.equalsIgnoreCase(address)) byNonce.forEach((n, tx) -> held.put(Long.parseLong(n), (String) tx.get("hash")));
            });
        }
        return held;
    }

    // ---- what only a private test node offers

    public void setNextBaseFee(long wei) { call("anvil_setNextBlockBaseFeePerGas", hex(wei)); }

    public void mine(long baseFee) {
        setNextBaseFee(baseFee);
        call("evm_mine");
        setNextBaseFee(baseFee);
    }

    /** Throws the newest block away and puts an empty one in its place. */
    public void replaceLastBlock(long baseFee) {
        call("anvil_reorg", 1, List.of());
        setNextBaseFee(baseFee);
    }

    public String snapshot() { return (String) call("evm_snapshot"); }

    public void restore(String snapshot, long baseFee) {
        call("evm_revert", snapshot);
        setNextBaseFee(baseFee);
    }

    public void setBalance(String address, BigInteger wei) { call("anvil_setBalance", address, Numeric.toHexStringWithPrefix(wei)); }

    public void giveTokens(String token, String address, long amount) { issuerSends(token, transferData(address, amount)); }

    public void blockPayee(String token, String address) {
        issuerSends(token, FunctionEncoder.encode(new Function("setBlocked",
                List.of(new Address(address), new org.web3j.abi.datatypes.Bool(true)), List.of())));
    }

    public String deployToken(String wallet, long supply) {
        String code;
        try (var in = Node.class.getResourceAsStream("/chain/DemoDollar.bin")) {
            code = new String(in.readAllBytes(), StandardCharsets.US_ASCII).trim();
        } catch (IOException e) {
            throw new IllegalStateException(e);
        }
        String args = FunctionEncoder.encodeConstructor(Arrays.asList(new Address(wallet), new Uint256(supply)));
        issuerSends(null, "0x" + code + args);
        return ContractUtils.generateContractAddress(issuer.getAddress(), BigInteger.ZERO);
    }

    static String transferData(String to, long amount) {
        return FunctionEncoder.encode(new Function("transfer", List.of(new Address(to), new Uint256(amount)), List.of()));
    }

    private void issuerSends(String to, String data) {
        long nonce = nextNonce(issuer.getAddress(), block());
        var tx = RawTransaction.createTransaction(CHAIN_ID, BigInteger.valueOf(nonce), BigInteger.valueOf(1_500_000),
                to, BigInteger.ZERO, data, BigInteger.valueOf(Rules.GWEI), BigInteger.valueOf(20_000 * Rules.GWEI));
        sendRaw(Numeric.toHexString(TransactionEncoder.signMessage(tx, CHAIN_ID, issuer)));
    }

    private Object call(String method, Object... params) {
        return send(new Request<>(method, List.of(params), service, Any.class)).getResult();
    }

    private <T extends Response<?>> T send(Request<?, T> request) {
        T answer = raw(request);
        if (answer.hasError()) throw new Refused(answer.getError().getMessage());
        return answer;
    }

    private synchronized <T extends Response<?>> T raw(Request<?, T> request) {
        try {
            return request.send();
        } catch (IOException e) {
            log.warn("node did not answer {}", request.getMethod());
            throw Problem.nodeSilent();
        }
    }

    private static String hex(long v) { return "0x" + Long.toHexString(v); }
}
