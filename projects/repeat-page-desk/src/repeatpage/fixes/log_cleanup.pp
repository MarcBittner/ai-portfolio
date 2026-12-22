# Applies only when logs are what filled the disk. Database growth still pages.
class it_base::log_cleanup {
  file { '/etc/logrotate.d/it-services':
    ensure  => file,
    mode    => '0644',
    content => "/var/log/it-services/*.log {\n  daily\n  rotate 7\n  maxsize 200M\n  compress\n  missingok\n  copytruncate\n}\n",
  }

  file { '/etc/systemd/journald.conf.d':
    ensure => directory,
  }

  file { '/etc/systemd/journald.conf.d/size.conf':
    ensure  => file,
    content => "[Journal]\nSystemMaxUse=500M\n",
    notify  => Service['systemd-journald'],
  }

  service { 'systemd-journald':
    ensure => running,
  }
}
