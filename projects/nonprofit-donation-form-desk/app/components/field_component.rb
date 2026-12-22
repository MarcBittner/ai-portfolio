class FieldComponent < ViewComponent::Base
  def initialize(name:, label:, type: "text", autocomplete: nil)
    @name, @label, @type, @autocomplete = name, label, type, autocomplete
  end
end
