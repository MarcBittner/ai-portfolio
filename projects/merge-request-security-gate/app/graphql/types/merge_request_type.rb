module Types
  class MergeRequestType < BaseObject
    field :iid, Integer, null: false
    field :title, String, null: false
    field :author, String, null: false
    field :source_branch, String, null: false
    field :head_sha, String, null: false
    field :state, String, null: false
    field :mergeable, Boolean, null: false
    field :jobs, [JobType], null: false
    field :findings, [FindingType], null: false
    field :rules, [RuleType], null: false
    field :events, [EventType], null: false

    def mergeable = Gate.mergeable?(object)
    def rules = Gate.rules(object)
    def events = object.events.limit(20)
  end
end
