require "fileutils"
require "json"
require "pathname"

module Language
  module Python
    module Virtualenv
    end
  end
end

class Pathname
  def install(*sources)
    FileUtils.mkdir_p(self)
    FileUtils.cp_r(sources.flatten, self)
  end

  def install_symlink(entries)
    entries.each { |source, name| (self/name).make_symlink(source) }
  end
end

class Formula
  class << self
    attr_reader :release_url, :checksum, :resources

    def [](name)
      Struct.new(:opt_bin).new(Pathname(ENV.fetch("TEST_PREFIX"))/name/"bin")
    end

    %i[desc homepage version depends_on test on_intel].each do |name|
      define_method(name) { |*| nil }
    end

    def on_arm
      yield
    end

    def url(value)
      @release_url = value
    end

    def sha256(value)
      @checksum = value
    end

    def resource(name, &block)
      resource = Resource.new
      resource.instance_eval(&block)
      (@resources ||= {})[name] = resource
    end
  end

  class Resource
    attr_reader :release_url, :checksum

    def url(value, using:)
      @release_url = value
    end

    def sha256(value)
      @checksum = value
    end

    def downloader
      Struct.new(:basename).new(File.basename(release_url))
    end

    def stage
      yield
    end
  end

  attr_reader :wheel_install

  def prefix
    Pathname(ENV.fetch("TEST_KEG"))
  end

  def libexec
    prefix / "libexec"
  end

  def bin
    prefix / "bin"
  end

  def opt_bin
    Pathname(ENV.fetch("TEST_PREFIX")) / "opt/tuicolors/bin"
  end

  def man1
    prefix / "share/man/man1"
  end

  def man5
    prefix / "share/man/man5"
  end

  def resource(name)
    self.class.resources.fetch(name)
  end

  def virtualenv_create(path, python, system_site_packages:)
    FileUtils.mkdir_p(path/"bin")
    (path/"bin/python").write(
      "#!/bin/sh\nprintf '%s\\n' \"$TUICOLORS_EXECUTABLE\" \"$1\"\n"
    )
    (path/"bin/python").chmod(0o755)
    @wheel_install = { interpreter: python.to_s, isolated: !system_site_packages }
    self
  end

  def pip_install(wheel)
    @wheel_install[:wheel] = wheel.basename.to_s
  end
end

load(ARGV.fetch(0))
formula = Tuicolors.new
FileUtils.mkdir_p(formula.bin)
formula.install
puts JSON.generate(release: Tuicolors.release_url, checksum: Tuicolors.checksum,
                   wheel_install: formula.wheel_install, caveats: formula.caveats)
