module Types
  class JobType < BaseObject
    field :stage, String, null: false
    field :name, String, null: false
    field :status, String, null: false
    field :detail, String
  end
end
