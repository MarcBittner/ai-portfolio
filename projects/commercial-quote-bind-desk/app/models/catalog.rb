module Catalog
  DATA = YAML.safe_load_file(Rails.root.join("config/catalog.yml")).freeze

  def self.classes = DATA.fetch("classes")
  def self.carriers = DATA.fetch("carriers")
  def self.guidance = DATA.fetch("guidance")
  def self.underwriting = DATA.fetch("underwriting")
  def self.label(code) = classes.dig(code, "label")
  def self.passage(id) = guidance.find { |g| g["id"] == id }
  def self.states = carriers.flat_map { |c| c["state_factors"].keys }.uniq.sort
end
