"""Three made-up software businesses, each as a snapshot of the repository a new lead would inherit."""

COMPANIES = {
    "kennel": {
        "name": "Boarding-kennel bookings",
        "stack": "Ruby on Rails 5",
        "team": "2 engineers, 9 years of code",
        "files": {
            "README.md": "To deploy: ask Sam. He SSHes to the box, runs git pull and restarts Passenger.",
            "Gemfile": "gem 'rails', '~> 5.0'",
            "config/database.yml": "production:\n  username: root\n  password: kennel2017!",
            "app/models/invoice.rb": "class Invoice < ApplicationRecord; def late_fee; end; end",
            "app/models/booking.rb": "class Booking < ApplicationRecord; end",
            "app/controllers/bookings_controller.rb": "class BookingsController < ApplicationController; end",
        },
        "next_module": "app/models/invoice.rb",
        "backlog": ["Text owners the day before drop-off", "Waive the late fee on a customer's first late invoice",
                    "Vaccination expiry warning at check-in", "Deposit for holiday bookings"],
    },
    "dentallab": {
        "name": "Dental-lab case tracking",
        "stack": ".NET Framework 4.7",
        "team": "3 engineers, 11 years of code",
        "files": {
            "README.md": "Release: build in Visual Studio on the office PC, copy bin/ to the server over RDP.",
            "LabTracker.sln": "Microsoft Visual Studio Solution File",
            "Web.config": '<connectionStrings><add connectionString="Server=db1;User Id=sa;Password=Lab!2015" /></connectionStrings>',
            "Billing/RushPricing.cs": "public class RushPricing { public decimal Price(Case c) => 0; }",
            "Cases/CaseController.cs": "public class CaseController {}",
            ".github/workflows/build.yml": "on: push\njobs:\n  build:\n    runs-on: windows-latest\n    steps:\n      - run: msbuild LabTracker.sln",
        },
        "next_module": "Billing/RushPricing.cs",
        "backlog": ["Dentist portal shows case status", "No rush surcharge on remakes that are the lab's fault",
                    "Photo upload on a case", "Monthly statement as PDF"],
    },
    "marina": {
        "name": "Marina slip rentals",
        "stack": "PHP 7, no framework",
        "team": "1 engineer, 14 years of code",
        "files": {
            "README.txt": "Edit files on the server with FTP. Make a copy first (index_old.php).",
            "index.php": "<?php include 'inc/db.php';",
            "inc/db.php": "<?php $api_key = 'EXAMPLE-ONLY-KEY'; $db_pass = 'harbor99';",
            "billing/proration.php": "<?php function prorate($rate, $days) {}",
            "index_old.php": "<?php // do not delete",
            "tests/smoke_test.php": "<?php assert(true);",
        },
        "next_module": "billing/proration.php",
        "backlog": ["Online payment link on invoices", "Prorate a boat that leaves mid-month",
                    "Waiting list for large slips", "Export for the accountant"],
    },
}
