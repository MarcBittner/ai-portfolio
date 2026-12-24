class Order < ApplicationRecord
  class IllegalTransition < StandardError; end

  class_attribute :transitions, default: {}

  def self.transition(from, to:)
    self.transitions = transitions.merge(from.to_s => Array(to).map(&:to_s))
    Array(to).each do |state|
      define_method("#{state}!") { move_to(state.to_s) } unless method_defined?("#{state}!")
    end
  end

  transition :placed, to: %i[paid refused]
  transition :paid, to: %i[picking shipped cancelled]
  transition :picking, to: %i[shipped cancelled]

  def can_move_to?(state) = transitions.fetch(self.state, []).include?(state.to_s)

  def move_to(state)
    raise IllegalTransition, "#{number} cannot go from #{self.state} to #{state}" unless can_move_to?(state)

    update!(state: state)
  end
end
