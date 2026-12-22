module Types
  class EventType < BaseObject
    field :id, ID, null: false
    field :actor, String, null: false
    field :message, String, null: false
  end
end
