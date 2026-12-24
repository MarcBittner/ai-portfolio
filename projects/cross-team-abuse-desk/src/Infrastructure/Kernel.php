<?php

declare(strict_types=1);

namespace Abuse\Infrastructure;

use Abuse\Domain\Replay;
use Abuse\Domain\Response;
use Abuse\Domain\RiskRegister;
use Abuse\Domain\Scenario;
use Symfony\Bundle\FrameworkBundle\FrameworkBundle;
use Symfony\Bundle\FrameworkBundle\Kernel\MicroKernelTrait;
use Symfony\Component\DependencyInjection\Loader\Configurator\ContainerConfigurator;
use Symfony\Component\HttpKernel\Kernel as BaseKernel;
use Symfony\Component\Routing\Loader\Configurator\RoutingConfigurator;

use function Symfony\Component\DependencyInjection\Loader\Configurator\service;

final class Kernel extends BaseKernel
{
    use MicroKernelTrait;

    public function registerBundles(): iterable
    {
        yield new FrameworkBundle();
    }

    public function getProjectDir(): string
    {
        return \dirname(__DIR__, 2);
    }

    protected function configureContainer(ContainerConfigurator $container): void
    {
        $container->extension('framework', ['secret' => 'unused-no-sessions']);
        $services = $container->services();
        $container->parameters()->set('env(DESK_DB)', '');
        $services->set(Store::class)->args(['%env(DESK_DB)%']);
        $services->set(Scenario::class);
        $services->set(Response::class);
        $services->set(Replay::class);
        $services->set(RiskRegister::class);
        $services->set(ApiController::class)->public()
            ->args([service(Scenario::class), service(Response::class), service(Replay::class), service(RiskRegister::class), service(Store::class), '%kernel.project_dir%/public']);
    }

    protected function configureRoutes(RoutingConfigurator $routes): void
    {
        $add = fn (string $name, string $path, string $action, string $method) => $routes->add($name, $path)->controller([ApiController::class, $action])->methods([$method])->requirements(['id' => '[a-z]{1,20}']);
        $add('health', '/health', 'health', 'GET');
        $add('state', '/api/state', 'state', 'GET');
        $add('respond', '/api/campaigns/{id}/response', 'respond', 'POST');
        $add('replay', '/api/campaigns/{id}/replay', 'replay', 'GET');
        $add('close', '/api/campaigns/{id}/fix', 'close', 'POST');
        $add('reset', '/api/reset', 'reset', 'POST');
        $add('page', '/', 'page', 'GET');
    }
}
