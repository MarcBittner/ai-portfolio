// SPDX-License-Identifier: MIT
pragma solidity ^0.8.24;

/// Test-only pool. Amounts are whole test dollars; nothing here has value.
contract CampaignPool {
    enum Kind { Claim, Swap, Stake, Supply, Borrow, Loop }

    struct Account {
        uint256 cash;
        uint256 tbill;
        uint256 staked;
        uint256 supplied;
        uint256 debt;
        bool claimed;
    }

    uint256 public constant FAUCET = 10_000;
    uint256 public constant MAX_LTV_BPS = 7_000;

    mapping(address => Account) public accounts;

    event Activity(address indexed wallet, uint8 indexed kind, uint256 amount);

    function claim() external {
        Account storage a = accounts[msg.sender];
        require(!a.claimed, "faucet already claimed");
        a.claimed = true;
        a.cash += FAUCET;
        emit Activity(msg.sender, uint8(Kind.Claim), FAUCET);
    }

    function swap(uint256 amount) external {
        Account storage a = accounts[msg.sender];
        require(amount > 0 && amount <= a.cash, "not enough test dollars");
        a.cash -= amount;
        a.tbill += amount;
        emit Activity(msg.sender, uint8(Kind.Swap), amount);
    }

    function stake(uint256 amount) external {
        Account storage a = accounts[msg.sender];
        require(amount > 0 && amount <= a.tbill, "not enough tTBILL");
        a.tbill -= amount;
        a.staked += amount;
        emit Activity(msg.sender, uint8(Kind.Stake), amount);
    }

    function supply(uint256 amount) external {
        Account storage a = accounts[msg.sender];
        require(amount > 0 && amount <= a.tbill, "not enough tTBILL");
        a.tbill -= amount;
        a.supplied += amount;
        emit Activity(msg.sender, uint8(Kind.Supply), amount);
    }

    function borrow(uint256 amount) external {
        Account storage a = accounts[msg.sender];
        require(amount > 0 && amount <= headroom(a), "borrow would pass 70% loan-to-value");
        a.debt += amount;
        a.cash += amount;
        emit Activity(msg.sender, uint8(Kind.Borrow), amount);
    }

    /// Borrow, swap back into tTBILL and supply again, up to three times in one transaction.
    function loop(uint256 rounds) external {
        require(rounds > 0 && rounds <= 3, "1 to 3 rounds");
        Account storage a = accounts[msg.sender];
        uint256 total;
        for (uint256 i; i < rounds; ++i) {
            uint256 amount = headroom(a);
            if (amount == 0) break;
            a.debt += amount;
            a.supplied += amount;
            total += amount;
        }
        require(total > 0, "supply tTBILL before looping");
        emit Activity(msg.sender, uint8(Kind.Loop), total);
    }

    function headroom(Account storage a) private view returns (uint256) {
        uint256 limit = (a.supplied * MAX_LTV_BPS) / 10_000;
        return limit > a.debt ? limit - a.debt : 0;
    }
}
