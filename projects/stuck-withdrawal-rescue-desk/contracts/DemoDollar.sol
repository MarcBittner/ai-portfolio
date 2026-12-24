// SPDX-License-Identifier: UNLICENSED
// Built with solc 0.9.0, optimizer on (200 runs), EVM version paris, no metadata hash. Output: src/main/resources/chain/DemoDollar.bin
pragma solidity >=0.8.24;

contract DemoDollar {
    string public constant name = "Demo Dollar";
    string public constant symbol = "DUSD";
    uint8 public constant decimals = 6;
    mapping(address => uint256) public balanceOf;
    mapping(address => bool) public blocked;
    address public immutable issuer = msg.sender;

    event Transfer(address indexed from, address indexed to, uint256 value);

    constructor(address wallet, uint256 supply) {
        balanceOf[wallet] = supply;
        emit Transfer(address(0), wallet, supply);
        balanceOf[msg.sender] += supply;
        emit Transfer(address(0), msg.sender, supply);
    }

    function setBlocked(address account, bool value) external {
        require(msg.sender == issuer, "not issuer");
        blocked[account] = value;
    }

    function transfer(address to, uint256 value) external returns (bool) {
        require(!blocked[to], "payee is blocked");
        require(balanceOf[msg.sender] >= value, "not enough DUSD");
        balanceOf[msg.sender] -= value;
        balanceOf[to] += value;
        emit Transfer(msg.sender, to, value);
        return true;
    }
}
