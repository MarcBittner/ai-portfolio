<?php

declare(strict_types=1);

namespace Review\Infrastructure;

use Review\Application\ReviewChange;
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
        $services->set(ReviewChange::class);
        $services->set(SampleChanges::class)->args(['%kernel.project_dir%/samples']);
        $services->set(ReviewController::class)->public()
            ->args([service(ReviewChange::class), service(SampleChanges::class), '%kernel.project_dir%/public']);
    }

    protected function configureRoutes(RoutingConfigurator $routes): void
    {
        $routes->add('health', '/health')->controller([ReviewController::class, 'health'])->methods(['GET']);
        $routes->add('changes', '/api/changes')->controller([ReviewController::class, 'changes'])->methods(['GET']);
        $routes->add('review', '/api/review')->controller([ReviewController::class, 'review'])->methods(['POST']);
        $routes->add('page', '/')->controller([ReviewController::class, 'page'])->methods(['GET']);
    }
}
