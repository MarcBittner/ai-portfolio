namespace Cutover.Api;

public interface IQuery<TResult>;
public interface ICommand<TResult>;
public interface IQueryHandler<in TQuery, out TResult> where TQuery : IQuery<TResult> { TResult Handle(TQuery query); }
public interface ICommandHandler<in TCommand, out TResult> where TCommand : ICommand<TResult> { TResult Handle(TCommand command); }
