<?php

declare(strict_types=1);

namespace Safety\Infrastructure;

use Safety\Application\Desk;
use Safety\Domain\Classifier;
use Safety\Domain\Deletion;
use Safety\Domain\Permissions;
use Safety\Domain\Policy;
use Safety\Domain\Threshold;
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
        $container->parameters()->set('env(DESK_DB)', '')->set('env(LLM_GATEWAY_URL)', '');
        $services->set(Store::class)->args(['%env(DESK_DB)%']);
        $services->set(Classifier::class);
        $services->set(Policy::class);
        $services->set(Permissions::class);
        $services->set(Deletion::class);
        $services->set(Threshold::class)->args([service(Classifier::class)]);
        $services->set(Seed::class)->args([service(Store::class), service(Classifier::class)]);
        $services->set(Notice::class)->args(['%env(LLM_GATEWAY_URL)%']);
        $services->set(Desk::class)->args([service(Store::class), service(Permissions::class), service(Policy::class), service(Deletion::class)]);
        $services->set(ApiController::class)->public()
            ->args([service(Desk::class), service(Seed::class), service(Notice::class), service(Threshold::class), service(Store::class), '%kernel.project_dir%/public']);
    }

    protected function configureRoutes(RoutingConfigurator $routes): void
    {
        $add = fn (string $name, string $path, string $action, string $method) => $routes->add($name, $path)->controller([ApiController::class, $action])->methods([$method])->requirements(['id' => '\d{1,9}']);
        $add('health', '/health', 'health', 'GET');
        $add('overview', '/api/overview', 'overview', 'GET');
        $add('case', '/api/cases/{id}', 'showCase', 'GET');
        $add('decide', '/api/cases/{id}/decision', 'decide', 'POST');
        $add('notice', '/api/cases/{id}/notice', 'notice', 'POST');
        $add('reverse', '/api/enforcements/{id}/reverse', 'reverse', 'POST');
        $add('member', '/api/members/{id}', 'member', 'GET');
        $add('age', '/api/members/{id}/age-check', 'age', 'POST');
        $add('deletion', '/api/members/{id}/deletion', 'deletion', 'POST');
        $add('threshold', '/api/threshold', 'replay', 'GET');
        $add('audit', '/api/audit', 'audit', 'GET');
        $add('reset', '/api/reset', 'reset', 'POST');
        $add('page', '/', 'page', 'GET');
    }
}
