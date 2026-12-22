require "test_helper"

class GraphqlTest < ActionDispatch::IntegrationTest
  setup { Sample.load! }

  def gql(query, variables = {})
    post "/graphql", params: { query: query, variables: variables }, as: :json
    response.parsed_body
  end

  test "lists merge requests with their rules" do
    list = gql("{ mergeRequests { iid mergeable rules { name passed } findings { onTarget blocking } } }")["data"]["mergeRequests"]
    assert_equal [41, 42, 43, 44], list.map { |m| m["iid"] }
    assert_equal false, list.first["mergeable"]
  end

  test "a refused merge comes back as a GraphQL error" do
    body = gql('mutation { merge(iid: 41, headSha: "a1f09c2e", role: "maintainer") { mergeRequest { state } } }')
    assert_match(/Blocked/, body["errors"][0]["message"])
  end

  test "approve returns the updated merge request" do
    body = gql('mutation { approve(iid: 43, headSha: "c05e8a91", role: "maintainer") { mergeRequest { mergeable } } }')
    assert_equal true, body["data"]["approve"]["mergeRequest"]["mergeable"]
  end
end
