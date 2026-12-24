Feature: Requests wait for a database connection while the database is idle

  # 20 requests, a credit check of 600 ms, 4 connections, a wait limit of 1000 ms.
  # One connection serves a request at 0 ms and one at 600 ms. The next would wait 1200 ms.
  # So 4 connections serve 8 requests and 12 give up.

  Scenario: The credit check runs inside the transaction
    When 20 orders arrive with the version "inside"
    Then 8 orders are answered and 12 fail
    And the thread dump of that moment says "REMOTE_CALL"
    And the line to look at is in "CreditClient.check"
    And 0 results are wrong

  # 20 orders and 5 other pages in 2 turns need 13 connections. At 40 orders, 2 x 13 = 26 are served.
  Scenario: A bigger pool serves this load, but not twice the load
    Given a pool of 13 connections
    When 20 orders arrive with the version "inside"
    Then 20 orders are answered and 0 fail
    And 0 other pages fail
    When 40 orders arrive with the version "inside"
    Then 26 orders are answered and 14 fail

  Scenario: The credit check moves out, and an order that changed meanwhile is approved unseen
    When 20 orders arrive with the version "outside"
    Then 20 orders are answered and 0 fail
    And 1 results are wrong

  Scenario: The credit check moves out and the version of the order is compared
    When 20 orders arrive with the version "compared"
    Then 20 orders are answered and 0 fail
    And 0 results are wrong
    When 40 orders arrive with the version "compared"
    Then 40 orders are answered and 0 fail
    And 0 results are wrong

  Scenario: Every request needs a second connection for its audit row
    When 20 orders arrive with the version "audit-new"
    # Once the first ones give up, chance decides who gets their connections. So this is a lower limit.
    Then at least 10 fail
    And the thread dump of that moment says "SECOND_CONNECTION"

  Scenario: One connection more than there are requests lets them finish, until more requests come
    Given a pool of 21 connections
    When 20 orders arrive with the version "audit-new"
    Then 20 orders are answered and 0 fail
    When 40 orders arrive with the version "audit-new"
    Then at least 10 fail
    And the thread dump of that moment says "SECOND_CONNECTION"

  Scenario: The audit row joins the transaction and is lost with it
    When 20 orders arrive with the version "audit-joined"
    Then 20 orders are answered and 0 fail
    And 3 results are wrong

  Scenario: The audit row is written after the transaction
    When 20 orders arrive with the version "audit-after"
    Then 20 orders are answered and 0 fail
    And 0 results are wrong
