"""The GraphQL calls. The caller's district comes from its key, never from the query."""

import time

import graphene
from django.db import IntegrityError, transaction
from graphene_django import DjangoObjectType

from . import models
from .names import district
from .queues import queue_for, redis, waiting_key
from .tasks import confirm


class Pupil(DjangoObjectType):
    district_name = graphene.String(required=True)

    class Meta:
        model = models.Pupil
        fields = ("id", "pupil_number", "full_name", "grade")

    def resolve_district_name(self, info):
        return district(self.district_id)


class Application(DjangoObjectType):
    class Meta:
        model = models.Application
        fields = ("id", "school", "pupil")


class CachedPupil(graphene.ObjectType):
    full_name = graphene.String(required=True)
    district_name = graphene.String(required=True)
    from_cache = graphene.Boolean(required=True)


def cache_key(run, caller, number, schema):
    if schema == "bare":
        return f"pupil:{run}:{number}"
    return f"pupil:{run}:{caller}:{number}"


class Query(graphene.ObjectType):
    pupil = graphene.Field(Pupil, id=graphene.ID(required=True))
    pupils = graphene.List(graphene.NonNull(Pupil), required=True)
    application = graphene.Field(Application, id=graphene.ID(required=True))
    pupil_by_number = graphene.Field(CachedPupil, number=graphene.String(required=True))

    def resolve_pupil(self, info, id):
        return models.Pupil.objects.filter(id=id).first()

    def resolve_pupils(self, info):
        # The filter on the district is forgotten here: only the database stands in the way.
        return models.Pupil.objects.filter(run_id=info.context.claims["r"])

    def resolve_application(self, info, id):
        return models.Application.objects.filter(id=id).first()

    def resolve_pupil_by_number(self, info, number):
        claims = info.context.claims
        key = cache_key(claims["r"], claims["d"], int(number), claims["s"])
        cached = redis().hgetall(key)
        if cached:
            return CachedPupil(full_name=cached[b"name"].decode(), district_name=cached[b"district"].decode(),
                               from_cache=True)
        found = models.Pupil.objects.filter(run_id=claims["r"], pupil_number=int(number)).first()
        if found is None:
            return None
        redis().hset(key, mapping={"name": found.full_name, "district": district(found.district_id)})
        redis().expire(key, 600)
        return CachedPupil(full_name=found.full_name, district_name=district(found.district_id), from_cache=False)


class SubmitApplication(graphene.Mutation):
    class Arguments:
        pupil_number = graphene.String(required=True)
        school = graphene.String(required=True)
        client_key = graphene.String(required=True)

    already_there = graphene.Boolean(required=True)

    def mutate(self, info, pupil_number, school, client_key):
        claims = info.context.claims
        run, caller = claims["r"], claims["d"]
        pupil = models.Pupil.objects.get(run_id=run, district_id=caller, pupil_number=int(pupil_number))
        # A sender that never heard the answer sends again; the key makes that harmless.
        try:
            with transaction.atomic():
                application = models.Application.objects.create(
                    run_id=run, district_id=caller, pupil=pupil, school=school[:80], client_key=client_key[:64],
                )
        except IntegrityError:
            if not models.Application.objects.filter(run_id=run, district_id=caller, client_key=client_key).exists():
                raise
            return SubmitApplication(already_there=True)

        def queue():
            redis().zadd(waiting_key(caller), {str(application.id): time.time()})
            confirm.apply_async(args=[application.id, caller, run, claims["s"]],
                                queue=queue_for(claims["m"], caller))

        transaction.on_commit(queue)
        return SubmitApplication(already_there=False)


class AddPupil(graphene.Mutation):
    """A staff form that trusts the district number it is sent."""

    class Arguments:
        district_number = graphene.Int(required=True)
        pupil_number = graphene.String(required=True)
        full_name = graphene.String(required=True)

    added = graphene.Boolean(required=True)

    def mutate(self, info, district_number, pupil_number, full_name):
        try:
            with transaction.atomic():
                models.Pupil.objects.create(
                    run_id=info.context.claims["r"], district_id=district_number,
                    pupil_number=int(pupil_number), full_name=full_name[:80], grade=1,
                )
        except IntegrityError as error:
            if "pupil_number_taken" in str(error):
                raise ValueError("That pupil number is taken.") from None
            raise
        return AddPupil(added=True)


class Mutation(graphene.ObjectType):
    submit_application = SubmitApplication.Field()
    add_pupil = AddPupil.Field()


schema = graphene.Schema(query=Query, mutation=Mutation)
